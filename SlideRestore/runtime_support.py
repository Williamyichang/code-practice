"""Local engine discovery. Do not require a machine-wide PATH change."""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def find_tesseract(platform=None, env=None, which=None, root=ROOT):
    platform = sys.platform if platform is None else platform
    env = os.environ if env is None else env
    which = shutil.which if which is None else which
    setting = env.get('SLIDERESTORE_TESSERACT', '').strip().strip('"')
    config = root / 'tesseract-path.txt'
    if not setting and config.is_file():
        setting = config.read_text(encoding='utf-8-sig',errors='replace').strip().strip('"')
    if setting:
        path = Path(os.path.expandvars(setting)).expanduser()
        if path.is_absolute() and path.is_file():
            return str(path)
        return None
    if platform == 'win32':
        for folder in ('ProgramW6432','ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
            if not env.get(folder):
                continue
            parent = Path(env[folder])
            for base in ([parent/'Programs',parent] if folder=='LOCALAPPDATA' else [parent]):
                candidate = base / 'Tesseract-OCR' / 'tesseract.exe'
                if candidate.is_file():
                    return str(candidate)
        return which('tesseract.exe')
    return which('tesseract')


def ocr_command(executable, args, root=ROOT):
    # A local folder is optional. It must contain all desired languages.
    directory = root / 'tessdata'
    extra = ['--tessdata-dir', str(directory)] if any(directory.glob('*.traineddata')) else []
    if args==['--list-langs']:
        return [executable,*extra,*args]
    return [executable,*args[:2],*extra,*args[2:]]


def language_options(output):
    available = set(s.strip() for s in output.splitlines())
    options = [('chi_tra+eng','繁中與英文'),('chi_sim+eng','簡中與英文'),
               ('chi_tra','繁體中文'),('chi_sim','簡體中文'),('eng','僅英文')]
    return {code:'Tesseract '+label for code,label in options if set(code.split('+')) <= available}
