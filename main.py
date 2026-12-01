from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_groq import ChatGroq
from langchain_classic.chains import RetrievalQA
from dotenv import load_dotenv
import os
from langchain_community.document_loaders import(
    PyPDFLoader,
    TextLoader,
    CSVLoader,
    Docx2txtLoader,
)
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from sentence_transformers import CrossEncoder
from langchain_core.prompts import ChatPromptTemplate

#load env
load_dotenv()

api_key = os.getenv("API_KEY")

if not api_key:
    raise ValueError("No api key found in .env file")

#document loader
def load_document(file_path):
    extension = os.path.splitext(file_path)[1].lower()

    if extension == ".pdf":
        loader = PyPDFLoader(file_path)

    elif extension == ".csv":
        loader = CSVLoader(file_path)
    elif extension == ".txt":
        loader = TextLoader(file_path)
    
    else:
        raise ValueError("Unsupported file format")

    return loader.load()

# chunking
##document = load_document(file_path)
def chunk_documents(document):
    text_spliter = RecursiveCharacterTextSplitter(
        chunk_size = 1000,
        chunk_overlap=200
    )
    chunks = text_spliter.split_documents(document)
    return chunks

###chunks = text_spliter.split_documents(documents)
###chunks = text_spliter.split_text(documents)

def generate_embeddings(chunks):
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
    return embeddings

def vectorstores(embeddings,chunks):
    vector_store = Chroma.from_documents(
        documents=chunks,
        embedding = embeddings,
        persist_directory = "./chroma_db"
    )
    return vector_store

def BM25(chunks):
    bm25=BM25Retriever.from_documents(
        chunks,
        k =20
    )
    return bm25

def ensemble_retriever(bm25, vector_store):
    ensemble_retriever = EnsembleRetriever(
        retrievers=[bm25,vector_store.as_retriever()],
        weights=[0.5,0.5]
    )
    return ensemble_retriever

def hybrid_search(query,ensemble_retriever):
    results = ensemble_retriever.invoke(query)
    return results

reranker =CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")

def rerank_results(results,query):

    pairs = [(query,doc.page_content) for doc in results]

    scores = reranker.predict(pairs)

    ranked_doc = sorted(
        zip(results,scores),
        key = lambda x: x[1],
        reverse = True
    )
    
    return [doc for doc ,score in ranked_doc[:5]]

llm = ChatGroq(
model="openai/gpt-oss-20b",
temperature=0,
api_key=api_key
)


def gen_ans(query,documents):
    context="\n\n".join([doc.page_content for doc in documents])

    prompt = ChatPromptTemplate.from_messages([
        (
            "system","""
            You are a helpful assistant that answers questions based on the provided context.
            If the answer is not present in the context, say you don't know.
            explain each topic in detail and in best possible way.
            Context:{context}
            """),
            ("human","{questions}"
        )
    ]
    )

    chain = prompt | llm 

    response = chain.invoke({
        "context": context,
        "questions": query
    })

    return response.content

def main():
    file_path = input("Enter the file path: ")
    chunks = chunk_documents(load_document(file_path))
    embeddings = generate_embeddings(chunks)
    vector_store = vectorstores(embeddings, chunks)
    bm25 =BM25(chunks)
    retriever = ensemble_retriever(bm25,vector_store)
    while True:
        query = input("\nAsk a question (type exit to quit): ")
        if query.lower() == "exit":
            break
        results = hybrid_search(query, retriever)
        ranked_results = rerank_results(results, query)
        answer = gen_ans(query, ranked_results)
        print(answer)


if __name__ == "__main__":
    main()
