from langchain_google_genai import ChatGoogleGenerativeAI
import os
from dotenv import load_dotenv
import pyttsx3
import markdown  # <-- new import for Markdown to HTML conversion

load_dotenv()

def rag_qa(query: str, retriever, llm: ChatGoogleGenerativeAI) -> str:
    print(f"Processing RAG QA for query: '{query}'\n")

    # Step 1: Retrieve relevant documents
    retrieved_docs = retriever.retrieve(query, top_k=5, score_threshold=0.0)
    
    if not retrieved_docs:
        return "<p>No relevant documents found.</p>"

    # Step 2: Construct context from retrieved documents
    context = "\n\n".join([f"Document {doc['rank']}:\n{doc['content']}" for doc in retrieved_docs])

    # Step 3: Structured prompt for Gemini LLM
    prompt = f"""
Just remember You are an expert Indian legal assistant specializing in the Indian Penal Code (IPC) and dont wirte anything about this .
now follow this format strictly.
Use the context below to answer the user's query in a structured and detailed manner.  
Make sure to fill in all sections completely — including Classification of the Offense.  
Use Markdown formatting for headings, lists, bold, italics, etc.

Important: For Classification of the Offense:
- Punishment → use IPC guidelines from context.
- Cognizable → police can arrest without a warrant.
- Bailable → if maximum imprisonment ≤ 3 years, it is usually bailable; if > 3 years or life, it is non-bailable.
- Triable By → if offense is serious (imprisonment > 3 years or life), use Court of Session; otherwise use Magistrate First Class.

Context:
{context}

User Query:
{query}

Answer in Markdown format, fully filled out with headings, bullet points, and sections:

### 1. Relevant IPC Section and Title
### 2. Section Explanation
### 3. Simplified Meaning
### 4. Examples / Case Illustration
### 5. Classification of the Offense
"""

    # Step 4: Generate answer from LLM
    response = llm.invoke(prompt)

    # Step 5: Safely extract answer text
    if hasattr(response, "content"):
        if isinstance(response.content, list):
            answer_text = " ".join([c.text for c in response.content if hasattr(c, "text")]).strip()
        else:
            answer_text = str(response.content).strip()
    elif hasattr(response, "text"):
        answer_text = response.text.strip()
    else:
        answer_text = str(response).strip()

    # Step 6: Convert Markdown to HTML for frontend
    html_answer = markdown.markdown(answer_text, extensions=['extra'])
    html_answer = f"<div class='lawlens-answer'>{html_answer}</div>"

    # Step 7: Generate TTS audio
    try:
        engine = pyttsx3.init()
        audio_path = "static/answer.mp3"  # Ensure your Flask/static folder exists
        engine.save_to_file(html_answer, audio_path)
        engine.runAndWait()
        print(f"🔊 Saved speech output to {audio_path}")
    except Exception as e:
        print(f"⚠️ TTS generation failed: {e}")

    # Step 8: Print original answer for console
    print("\n=== Full Generated Answer ===\n")
    print(html_answer)
    print("\n=== End of Answer ===\n")

    return html_answer




# # Initialize Gemini LLM
# gemini_api_key = os.getenv("GOOGLE_API_KEY")
# llm = ChatGoogleGenerativeAI(
#     model="gemini-2.5-pro",
#     google_api_key=gemini_api_key,
# )


# ### Improved RAG Function
# def rag_qa(query: str, retriever, llm: ChatGoogleGenerativeAI) -> str:
#     print(f"Processing RAG QA for query: '{query}'\n")

#     # Step 1: Retrieve relevant documents
#     retrieved_docs = retriever.retrieve(query, top_k=5, score_threshold=0.0)
    
#     if not retrieved_docs:
#         return "No relevant documents found."

#     # Step 2: Construct context from retrieved documents
#     context = "\n\n".join([f"Document {doc['rank']}:\n{doc['content']}" for doc in retrieved_docs])

#     # Step 3: Structured prompt encouraging full detail
#     prompt = f"""
# You are an expert Indian legal assistant specializing in the Indian Penal Code (IPC).

# Use the context below to answer the user's query in a structured and detailed manner.  
# Make sure to fill in all sections completely — including Classification of the Offense.  
# Do not leave any bullet blank.

# Important: For Classification of the Offense:
# - Punishment → use IPC guidelines from context.
# - Cognizable → police can arrest without a warrant.
# - Bailable → if maximum imprisonment ≤ 3 years, it is usually bailable; if > 3 years or life, it is non-bailable.
# - Triable By → if offense is serious (imprisonment > 3 years or life), use Court of Session; otherwise use Magistrate First Class.

# Context:
# {context}

# User Query:
# {query}

# Answer in the following format, fully filled out:

# 1. **Relevant IPC Section and Title**  
#    - Mention the section number and title

# 2. **Section Explanation**  
#    - Quote or summarize key legal text

# 3. **Simplified Meaning**  
#    - Explain in plain language

# 4. **Examples / Case Illustration**  
#    - Provide 1–2 examples

# 5. **Classification of the Offense**  
#    - Punishment:  
#    - Cognizable / Non-Cognizable:  
#    - Bailable / Non-Bailable:  (consider value of property)
#    - Triable By:
# """

#     # Step 4: Generate answer
#     response = llm.invoke(prompt)

#     # Step 5: Safely extract answer text
#     if hasattr(response, "content"):
#         if isinstance(response.content, list):
#             answer = " ".join([c.text for c in response.content if hasattr(c, "text")]).strip()
#         else:
#             answer = str(response.content).strip()
#     elif hasattr(response, "text"):
#         answer = response.text.strip()
#     else:
#         answer = str(response).strip()

#     # Step 6: Print full answer safely
#     print("\n=== Full Generated Answer ===\n")
#     print(answer)
#     print("\n=== End of Answer ===\n")

#     return answer
