### Installing Ollama

https://ollama.com/download/windows

irm https://ollama.com/install.ps1 | iex

ollama --version

ollama pull phi4-mini
ollama pull nomic-embed-text
ollama pull mistral
ollama pull llama3.2
ollama pull gemma3
ollama pull qwen2.5

### Debugging Ollama

taskkill /IM ollama.exe /F
ollama serve

netstat -ano | findstr 11434
taskkill /PID <PID> /F

### Debugging Chroma DB

rmdir /s /q chroma_db
Remove-Item -Recurse -Force chroma_db

### Install Dependencies

pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

### Running the App

uvicorn backend_v2:app --reload

