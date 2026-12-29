"""Windows, con Anki chiuso: un'attività dell'Utilità di pianificazione avvia promemoria.ps1 ogni
giorno all'ora scelta. Si crea solo se l'utente lo chiede e si toglie dalle stesse impostazioni."""
import os
import subprocess
import sys
import tempfile
from datetime import date
from xml.sax.saxutils import escape

CARTELLA = os.path.dirname(os.path.abspath(__file__))
ATTIVITA = "Ripasso programmato - notifiche"
POWERSHELL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                          "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def disponibile():
    return sys.platform == "win32" and os.path.exists(POWERSHELL)


def _argomenti(cartella=CARTELLA):
    return ["-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "RemoteSigned",
            "-File", os.path.join(cartella, "promemoria.ps1")]


def xml(ora, cartella=CARTELLA):
    # StartWhenAvailable: se il computer era spento, l'avviso arriva quando si riaccende
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Avvisa quando ci sono carte da ripassare. Si toglie da Anki: Strumenti, Notifiche dei ripassi.</Description></RegistrationInfo>
  <Triggers><CalendarTrigger><StartBoundary>{date.today().isoformat()}T{ora:%H:%M}:00</StartBoundary>
    <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable><ExecutionTimeLimit>PT1M</ExecutionTimeLimit></Settings>
  <Actions Context="Author"><Exec><Command>{escape(POWERSHELL)}</Command>
    <Arguments>{escape(subprocess.list2cmdline(_argomenti(cartella)))}</Arguments></Exec></Actions>
</Task>
"""


def _schtasks(*argomenti):
    return subprocess.run(["schtasks", *argomenti], capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=30)


def pianifica(ora, nome=ATTIVITA, cartella=CARTELLA):
    """Crea o aggiorna l'attività. Restituisce False se Windows non lo permette."""
    fd, percorso = tempfile.mkstemp(suffix=".xml")
    try:
        with os.fdopen(fd, "w", encoding="utf-16") as f:
            f.write(xml(ora, cartella))
        return _schtasks("/Create", "/F", "/TN", nome, "/XML", percorso).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        os.remove(percorso)


def togli(nome=ATTIVITA):
    try:
        if _schtasks("/Query", "/TN", nome).returncode == 0:
            _schtasks("/Delete", "/F", "/TN", nome)
    except (OSError, subprocess.SubprocessError):
        pass


def prova():
    subprocess.Popen([POWERSHELL, *_argomenti(), "-Prova"], stdin=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
