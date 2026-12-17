# Patient health chat

Open any patient page, then select the navy speech bubble at the lower right. The chat supports free-text questions, follow-up messages, quick links to existing patient tools, and a reset button. Closing the panel preserves the current conversation. Clearing, reloading or leaving the patient area discards it. Keep personal identifiers out of chat. Use fictional examples during development.

When a patient mentions common symptoms or asks to consult a doctor, the chat offers **Contact a doctor online**. This shortcut opens the verified doctor directory so the patient can choose a slot. It sends no transcript to the doctor and creates no appointment. The browser uses phrase matching, including selected Hindi and Hinglish terms. Recognised emergency phrases suppress the shortcut. This is a navigation aid and cannot assess urgency.

## Source and scope

The floating panel is adapted from [MedSutra chatbot.tsx](https://github.com/lakshyaverma2414/data-pirates-medsutra/blob/dfa806ee87b212caec3a00c17190e7bcb03a8f12/frontend/other-modules/src/app/shared/components/chatbot.tsx). The chat service adapts its [AIChatService](https://github.com/lakshyaverma2414/data-pirates-medsutra/blob/dfa806ee87b212caec3a00c17190e7bcb03a8f12/ai/app/ai_module_service.py) and [OllamaClient](https://github.com/lakshyaverma2414/data-pirates-medsutra/blob/dfa806ee87b212caec3a00c17190e7bcb03a8f12/ai/app/ollama_client.py) to Django. The separate medical-chat page in that revision simulates replies. The floating component is the one wired to inference.

MedSutra references the [Ollama Llama 3.2 model](https://ollama.com/library/llama3.2). Its repository supplies the application code and configuration. Model weights are fetched separately. This adaptation retains the navy panel, animated launcher, message bubbles, quick-action layout and send controls. Branding, prompts and shortcuts are specific to SwasthyaAI. Hospital analytics, resource availability, dispatch, transfer logic and MedSutra's database are excluded. Review the upstream code permissions and model licence before redistribution.

## Running locally

1. Install frontend dependencies with `npm ci` inside `frontend`. Use the existing backend environment.
2. On Windows, use the portable Ollama executable in `.local-ai` or [install Ollama](https://docs.ollama.com/windows) on PATH. From the root run `.\start-health-chat.ps1 -Pull` once. The model download is about 2 GB. For later sessions run `.\start-health-chat.ps1`. The demo script attempts this automatically for the portable installation.
3. Alternatively start `ollama serve` and run `ollama pull llama3.2` on the machine running Django. Keep Ollama private on the loopback interface.
4. Run the existing demo or development servers. The default settings are `OLLAMA_PORT=11434` and `OLLAMA_MODEL=llama3.2`. If changing them, set the environment variables in both the launcher and Django. The first answer may take longer while the model loads.

## Data flow and checks

The React client posts a message and up to ten earlier turns to `POST /api/ai/chat` using the existing login. Django checks the patient role, rate-limits requests, bounds inputs, and calls Ollama on 127.0.0.1. Only chat content and the educational system prompt enter model generation. The feature creates no Supabase tables, file shares or persistent chat history. Requests already submitted can finish on the server after a user clears the UI.

The model can be wrong. It provides educational information and cannot diagnose, prescribe, arrange care or read a record. A small English phrase check gives an immediate emergency message for certain inputs. It cannot recognise every emergency. Seek local emergency help for urgent situations.

Run `backend\.venv\Scripts\python.exe backend/manage.py test screening.test_chat --settings=config.test_settings` to exercise the API without a model download. A 503 can indicate a stopped Ollama server, missing model, insufficient memory, an incomplete answer or a timeout. Confirm the model with the startup script and check the local server. Other patient tools continue to operate independently.
