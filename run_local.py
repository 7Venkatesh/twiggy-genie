"""Local launcher. Reuse running Ollama, or own a temporary local server."""
import webbrowser, threading, socket, os, shutil, subprocess, time
import httpx, uvicorn

def ready():
    try:
        return httpx.get("http://127.0.0.1:11434/api/tags",timeout=0.6,trust_env=False).is_success
    except httpx.HTTPError:
        return False

if __name__=="__main__":
    proc=None
    try:
        if os.getenv("LLM_PROVIDER")!="groq" and "LLM_URL" not in os.environ and shutil.which("ollama") and not ready():
            proc=subprocess.Popen(["ollama","serve"],env={**os.environ,"OLLAMA_HOST":"127.0.0.1:11434"})
            for _ in range(12):
                if ready() or proc.poll() is not None:
                    break
                time.sleep(0.5)
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1",8015))
            except OSError:
                sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        os.environ["APP_ORIGIN"]=url
        print("Twiggy Genie 5.1 -",url,flush=True)
        def launch():
            for _ in range(60):
                try:
                    if httpx.get(url+"/health",trust_env=False,timeout=1).is_success:
                        webbrowser.open(url)
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(.25)
        if os.getenv("TWIGGY_NO_BROWSER")!="1":
            threading.Thread(target=launch,daemon=True).start()
        uvicorn.run("main:app",host="127.0.0.1",port=port)
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
