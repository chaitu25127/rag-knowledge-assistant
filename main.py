# vercel looks for the FastAPI instance at the top level of main.py
from vercel.main import app


def main():
    from backend.services.pipeline import ask, ingest

    file_path = input("Enter the file path: ").strip().strip('"')
    retriever = ingest(file_path)
    print(f"indexed {file_path}")

    while True:
        query = input("\nAsk a question (type exit to quit): ").strip()
        if query.lower() == "exit":
            break
        if not query:
            continue
        print(ask(query, retriever))


if __name__ == "__main__":
    main()
