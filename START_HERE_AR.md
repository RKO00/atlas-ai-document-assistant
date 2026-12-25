# تشغيل المشروع على ويندوز

1. فك ضغط المشروع وافتح المجلد.
2. افتح PowerShell وشغّل Ollama، ثم نزّل النموذجين (مرة واحدة):
```powershell
ollama pull bge-m3
ollama pull qwen2.5:3b
```
3. افتح PowerShell داخل مجلد المشروع ثم:
```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```
4. افتح http://127.0.0.1:8001.
5. ارفع الملف التجريبي samples/company-policy.txt واسأل: ما الحد الأقصى لتعويض السفر؟
6. لاستخدام OpenRouter، أوقف الخادم Ctrl+C وعدّل ملف .env باستخدام notepad .env وضع مفتاحك بعد OPENROUTER_API_KEY=، ثم شغّل الخادم مجددًا. اختر OpenRouter ووافق على إرسال السؤال والمقتطفات للسحابة.

لتشغيله مرة أخرى:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

لا ترفع .env أو data أو .venv إلى GitHub. استخدم المستند التجريبي للتصوير. النموذج المحلي للتضمينات مطلوب حتى مع OpenRouter.
