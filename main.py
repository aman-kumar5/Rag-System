from flask import Flask, request, jsonify, render_template
from rag_service import get_answer

app = Flask(__name__)  

# Serve frontend
@app.route("/")
def home():
    return render_template("1.html")

# API endpoint for frontend queries
@app.route("/ask", methods=["POST"])
def ask():
    data = request.json
    query = data.get("query")  # Must match frontend JS key
    if not query:
        return jsonify({"error": "Query missing"}), 400

    try:
        answer = get_answer(query)
    except Exception as e:
        print(f"Error in get_answer: {e}")
        return jsonify({"answer": "Error fetching answer. Please try again."}), 500

    return jsonify({"answer": answer})

if __name__ == "__main__":
    app.run(debug=True, port=5000)