"""Optional AI model adapters. Each one is a separate small file.

Dulanjan's own design idea (from his ChatGPT chats): build the
assistant so ANY model - RWKV-LM, GPT4All, DeepSeek, an API model -
can be plugged in later, after a PC upgrade, without rebuilding the
core. That is exactly what this package is.

Rules every adapter follows:
- Importing it must never crash JARVIS (missing library = clear
  Sinhala message, core keeps working). No more 404/DLL dead ends.
- It never downloads anything by itself.
- Secrets come only from environment variables, never from code,
  and are never printed or logged.
"""
