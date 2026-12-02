from functools import lru_cache

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from backend.config import GROQ_API_KEY

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful assistant that answers questions based on the provided context.\n"
            "If the answer is not present in the context, say you don't know.\n"
            "Context: {context}",
        ),
        ("human", "{question}"),
    ]
)


@lru_cache(maxsize=1)
def get_llm():
    return ChatGroq(model="openai/gpt-oss-20b", temperature=0, api_key=GROQ_API_KEY)


def generate_answer(query, documents):
    context = "\n\n".join(doc.page_content for doc in documents)
    chain = PROMPT | get_llm()
    return chain.invoke({"context": context, "question": query}).content


def stream_answer(query, documents):
    context = "\n\n".join(doc.page_content for doc in documents)
    chain = PROMPT | get_llm()
    for chunk in chain.stream({"context": context, "question": query}):
        if chunk.content:
            yield chunk.content
