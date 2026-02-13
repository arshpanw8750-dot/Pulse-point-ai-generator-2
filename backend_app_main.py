from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
import uuid
import os
from .video_generator import VideoGenerator
from pathlib import Path

app = FastAPI(title="PulsePoint GenAI Video Generator")
OUT_DIR = Path("outputs")
OUT_DIR.mkdir(exist_ok=True)

jobs = {}  # simple in-memory job store: job_id -> dict

class GenerateRequest(BaseModel):
    prompt: str
    style: str = "default"
    length_seconds: int = 6
    fps: int = 12
    seed: int | None = None

@app.on_event("startup")
def startup():
    app.state.generator = VideoGenerator()

@app.post("/generate")
async def generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    out_path = OUT_DIR / f"{job_id}.mp4"
    jobs[job_id] = {"status": "queued", "output": str(out_path), "prompt": req.prompt}
    # schedule background generation
    background_tasks.add_task(run_generation, job_id, req.dict(), str(out_path))
    return {"job_id": job_id, "status": "queued"}

async def run_generation(job_id: str, params: dict, out_path: str):
    try:
        jobs[job_id]["status"] = "processing"
        generator: VideoGenerator = app.state.generator
        result_path = generator.generate(prompt=params["prompt"],
                                         style=params.get("style", "default"),
                                         length_seconds=params.get("length_seconds", 6),
                                         fps=params.get("fps", 12),
                                         seed=params.get("seed"),
                                         out_path=out_path)
        jobs[job_id]["status"] = "done"
        jobs[job_id]["result"] = result_path
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)

@app.get("/status/{job_id}")
def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="job not found")
    return jobs[job_id]