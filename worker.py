"""Questo processo parte solo dopo una richiesta esplicita di rinnovo."""
import subprocess, sys, time, msvcrt, json
from pose import HOME, ROOT, STATE

HOME.mkdir(parents=True, exist_ok=True)
with (HOME/"worker.lock").open("a+b") as lock:
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        sys.exit()
    previous=None
    while STATE.exists():
        rows=json.loads(STATE.read_text())
        if not rows: break
        if min(r["next"] for r in rows)>time.time():
            time.sleep(60)
            continue
        result=subprocess.run([sys.executable, ROOT/"pose.py", "rinnova"],
                              creationflags=subprocess.CREATE_NO_WINDOW)
        current=json.loads(STATE.read_text())
        missing=any(r["status"]=="Dispositivo assente" for r in current)
        state="error" if result.returncode else "offline" if missing else "ok"
        if current and state!=previous:
            path=HOME/"language.txt"
            lang=path.read_text().strip() if path.exists() else "it"
            messages={
                "it":["Rinnovo completato","Collega il dispositivo per il rinnovo","Rinnovo non riuscito. Controlla Pose."],
                "en":["Renewal complete","Connect your device to renew","Renewal failed. Check Pose."],
                "es":["Renovación completada","Conecta el dispositivo","Error de renovación. Revisa Pose."],
                "fr":["Renouvellement terminé","Connectez votre appareil","Échec du renouvellement. Vérifiez Pose."],
                "de":["Verlängerung abgeschlossen","Gerät verbinden","Verlängerung fehlgeschlagen. Pose prüfen."],
                "pt":["Renovação concluída","Conecte seu dispositivo","Falha na renovação. Verifique o Pose."]}
            message=messages.get(lang,messages["it"])[["ok","offline","error"].index(state)]
            subprocess.Popen([ROOT/"window"/"PoseDesktop.exe","--notify",message],creationflags=subprocess.CREATE_NO_WINDOW)
        previous=None if state=="ok" else state
        time.sleep(60 if missing else 300)
