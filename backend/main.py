from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Trash Report API", version="0.1.0", description="API учебного проекта «Сообщение о проблемной мусорке».")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"message": "Trash Report API is running"}

@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}
