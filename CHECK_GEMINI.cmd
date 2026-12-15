@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Move CHECK_GEMINI.cmd into the StudyFlow-AI folder next to SETUP.cmd.
  pause
  exit /b 1
)
set PYTHONPATH=backend
".venv\Scripts\python.exe" -c "import os,httpx; from dotenv import dotenv_values; c=dotenv_values('.env'); k=c.get('GEMINI_API_KEY') or ''; m=c.get('GEMINI_MODEL') or 'gemini-3.5-flash-lite'; print('Key present:',bool(k)); print('Model:',m); assert k,'No Gemini API key in .env'; r=httpx.post('https://generativelanguage.googleapis.com/v1beta/models/'+m+':generateContent',headers={'x-goog-api-key':k},json={'contents':[{'parts':[{'text':'Return a JSON object with a steps array containing two objects with title and minutes fields.'}]}],'generationConfig':{'responseMimeType':'application/json','temperature':0.2}},timeout=30); print('HTTP status:',r.status_code); print('Response:',r.text.replace(k,'[REDACTED]')[:3000])"
pause
