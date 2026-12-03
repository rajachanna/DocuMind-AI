import os
import uvicorn

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if __name__=="__main__":
    uvicorn.run("documind.api:app",host=os.getenv("HOST","127.0.0.1"),
                port=int(os.getenv("PORT","8000")),reload=os.getenv("DOCUMIND_RELOAD","0")=="1")
