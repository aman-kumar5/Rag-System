"""
ML Training Script: train_query_classifier.py

Trains and compares multiple classifiers (TF-IDF + Calibrated LinearSVC,
TF-IDF + RandomForest, TF-IDF + MultinomialNB) on the legal query dataset.
Selects the best-performing pipeline, saves it, and outputs evaluation metrics.
"""

import os
import json
import joblib
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(THIS_DIR)))
ROOT_DIR = os.path.dirname(BACKEND_DIR)
DATA_FILE = os.path.join(ROOT_DIR, "data", "legal_query_dataset.json")
MODEL_SAVE_PATH = os.path.join(BACKEND_DIR, "app", "ml", "query_classifier.joblib")

def main():
    if not os.path.exists(DATA_FILE):
        print(f"Data file not found at {DATA_FILE}. Run build_query_dataset.py first.")
        return

    print(f"Loading query dataset from {DATA_FILE}...")
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    df = pd.DataFrame(data)
    X = df["query"]
    y = df["category"]

    print(f"Total samples: {len(df)}")
    print("Classes distribution:")
    print(y.value_counts())
    print()

    # Shared TF-IDF configuration
    tfidf_params = dict(
        ngram_range=(1, 3),
        max_features=8000,
        sublinear_tf=True,
        stop_words="english",
        min_df=1,
        max_df=0.95
    )

    # Define candidate pipelines
    candidates = {
        "CalibratedSVM": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", CalibratedClassifierCV(
                estimator=LinearSVC(C=1.0, random_state=42, max_iter=5000),
                cv=3
            ))
        ]),
        "RandomForest": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", RandomForestClassifier(
                n_estimators=200,
                max_depth=None,
                min_samples_split=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1
            ))
        ]),
        "MultinomialNB": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", MultinomialNB(alpha=0.5))
        ]),
        "LogisticRegression": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", random_state=42))
        ]),
    }

    # Cross-validation comparison
    print("=" * 60)
    print("Cross-Validation Comparison (Stratified 5-Fold)")
    print("=" * 60)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    best_name = None
    best_score = (-1.0, -1.0)
    cv_results = {}

    for name, pipeline in candidates.items():
        try:
            scores = cross_validate(
                pipeline, X, y, cv=cv,
                scoring={"accuracy": "accuracy", "macro_f1": "f1_macro"},
                n_jobs=1,
            )
            acc_scores = scores["test_accuracy"]
            f1_scores = scores["test_macro_f1"]
            mean_acc, mean_f1 = float(acc_scores.mean()), float(f1_scores.mean())
            cv_results[name] = {"accuracy": mean_acc, "macro_f1": mean_f1}
            print(f"  {name:20s}: accuracy {mean_acc:.4f} (+/- {acc_scores.std():.4f}), macro-F1 {mean_f1:.4f}")
            if (mean_acc, mean_f1) > best_score:
                best_score = (mean_acc, mean_f1)
                best_name = name
        except Exception as e:
            print(f"  {name:20s}: FAILED - {e}")
            cv_results[name] = 0.0

    print(f"\n>>> Best model: {best_name} (CV accuracy: {best_score[0]:.4f}, macro-F1: {best_score[1]:.4f})")
    print()

    # Train-test split evaluation of the best model
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    best_pipeline = candidates[best_name]
    print(f"Training final {best_name} pipeline on {len(X_train)} samples...")
    best_pipeline.fit(X_train, y_train)

    y_pred = best_pipeline.predict(X_test)
    print("\n--- Classification Report ---")
    print(classification_report(y_test, y_pred, zero_division=0))

    print("--- Confusion Matrix ---")
    labels = np.sort(np.unique(y))
    cm = confusion_matrix(y_test, y_pred, labels=labels)
    cm_df = pd.DataFrame(cm, index=labels, columns=labels)
    print(cm_df)

    # Retrain on FULL dataset for production deployment
    print(f"\nRetraining {best_name} on FULL dataset ({len(X)} samples) for production...")
    production_pipeline = candidates[best_name]
    # Re-instantiate to avoid any data leakage
    if best_name == "CalibratedSVM":
        production_pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", CalibratedClassifierCV(
                estimator=LinearSVC(C=1.0, random_state=42, max_iter=5000),
                cv=3
            ))
        ])
    elif best_name == "RandomForest":
        production_pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", RandomForestClassifier(
                n_estimators=200,
                max_depth=None,
                min_samples_split=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1
            ))
        ])
    elif best_name == "MultinomialNB":
        production_pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", MultinomialNB(alpha=0.5))
        ])
    else:
        production_pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf", LogisticRegression(max_iter=3000, class_weight="balanced", random_state=42))
        ])

    production_pipeline.fit(X, y)

    # Quick sanity test on critical queries
    test_queries = [
        "My son got kidnapped",
        "if 2 people have a verbal argument inside college and then one of them raise hand on other",
        "i slap someone in argument and he complain to police as attempt to murder what to do",
        "police caught me drink and drive",
        "my driver stole my gold chain",
        "someone stole my bag",
        "I killed an attacker in self defence",
        "car crashed into bike rider died",
        "husband beating wife daily for dowry",
    ]
    print("\n--- Sanity Check: Critical Query Predictions ---")
    for q in test_queries:
        pred = production_pipeline.predict([q])[0]
        proba = production_pipeline.predict_proba([q])[0]
        top_idx = np.argmax(proba)
        conf = proba[top_idx]
        print(f"  [{conf:.3f}] {pred:35s} <- \"{q[:70]}\"")

    # Save production model
    os.makedirs(os.path.dirname(MODEL_SAVE_PATH), exist_ok=True)
    joblib.dump(production_pipeline, MODEL_SAVE_PATH)
    print(f"\nSuccessfully saved trained query classifier ({best_name}) to {MODEL_SAVE_PATH}")

if __name__ == "__main__":
    main()
