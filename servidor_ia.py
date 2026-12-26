import os
import shutil
import uuid
from typing import List

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from moviepy.editor import AudioFileClip, ImageClip, concatenate_videoclips

app = FastAPI(title="Servidor IA Video Musical")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMP_DIR = "temp_videos"
os.makedirs(TEMP_DIR, exist_ok=True)


def animar_foto_con_ia(ruta_imagen: str, ruta_audio_segmento: str, ruta_salida_clip: str) -> str:
    """
    Hook para integrar una IA de código abierto (ej. SadTalker, LivePortrait o AnimateDiff)
    cuando corras el servidor en una GPU (PC local o Google Colab).
    Mientras tanto, devuelve la imagen original para que el pipeline funcione sin fallar.
    """
    return ruta_imagen


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generar-video")
async def generar_video(
    fotos: List[UploadFile] = File(...),
    musica: UploadFile = File(...),
    usar_ia_boca: bool = Form(False),
):
    if not fotos:
        return {"error": "Debés enviar al menos una foto."}

    job_id = str(uuid.uuid4())
    job_dir = os.path.join(TEMP_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)

    ruta_musica = os.path.join(job_dir, musica.filename or "audio.mp3")
    with open(ruta_musica, "wb") as f:
        shutil.copyfileobj(musica.file, f)

    audio_clip = AudioFileClip(ruta_musica)
    duracion_total = audio_clip.duration or 1.0
    duracion_por_foto = duracion_total / len(fotos)

    clips = []
    try:
        for i, foto in enumerate(fotos):
            nombre_foto = foto.filename or f"foto_{i}.png"
            ruta_foto = os.path.join(job_dir, f"foto_{i}_{nombre_foto}")
            with open(ruta_foto, "wb") as f:
                shutil.copyfileobj(foto.file, f)

            if usar_ia_boca:
                inicio = i * duracion_por_foto
                fin = min((i + 1) * duracion_por_foto, duracion_total)
                ruta_audio_seg = os.path.join(job_dir, f"audio_seg_{i}.mp3")
                audio_clip.subclip(inicio, fin).write_audiofile(ruta_audio_seg, logger=None)
                ruta_foto = animar_foto_con_ia(ruta_foto, ruta_audio_seg, job_dir)

            clip = (
                ImageClip(ruta_foto)
                .set_duration(duracion_por_foto)
                .resize(height=1080)
                .crossfadein(0.4)
                .on_color(size=(1920, 1080), color=(0, 0, 0), pos="center")
            )
            clips.append(clip)

        video_final = concatenate_videoclips(clips, method="compose").set_audio(audio_clip)
        ruta_salida = os.path.join(TEMP_DIR, f"youtube_{job_id}.mp4")

        video_final.write_videofile(
            ruta_salida,
            fps=30,
            codec="libx264",
            audio_codec="aac",
            threads=4,
            logger=None,
        )
    finally:
        for c in clips:
            c.close()
        audio_clip.close()

    return FileResponse(
        ruta_salida,
        media_type="video/mp4",
        filename="video_youtube_ia.mp4",
    )


# Levantar servidor:
# uvicorn servidor_ia:app --reload --port 8000
