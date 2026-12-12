# Monitoreo IoT de ruido + IA para la fase instructora del PAS (MD Jesús María)

Proyecto Final 92ST – Herramientas de Desarrollo Profesional TIC (UTP)

## Ejes integrados (rúbrica: ≥ 3)
| Eje | Implementación | Archivo |
|---|---|---|
| IoT (recepción y visualización) | Nodo publica dB por MQTT al broker EMQX; dashboard en tiempo real | `sensor_sim.py`, `app.py` |
| IA generativa + Prompt Engineering | OpenAI Responses API con prompt estructurado (rol, contexto normativo, formato, restricciones) que redacta el pre-informe técnico | `core.py` |
| Automatización (bot) | Regla: 3 lecturas seguidas > ECA → registra CSV, alerta Telegram (opcional) y genera/guarda informe sin intervención | `core.py`, `app.py` |
| CI/CD + contenedores | Dockerfile + GitHub Actions: pytest → docker build → smoke test | `Dockerfile`, `.github/workflows/ci.yml` |

## Paso a paso (Windows / VS Code)
```powershell
pip install -r requirements.txt
$env:OPENAI_API_KEY="sk-..."          # tu key
python -m pytest -v                     # 5 pruebas en verde
```
Terminal 1 (sensor IoT):
```powershell
python sensor_sim.py
```
Terminal 2 (dashboard):
```powershell
$env:OPENAI_API_KEY="sk-..."
streamlit run app.py
```
Se abre http://localhost:8501. Si la red bloquea MQTT (puerto 1883) marca **"Modo demo sin broker"** en la barra lateral.

Opcional Telegram: `$env:TELEGRAM_TOKEN="..."` y `$env:TELEGRAM_CHAT_ID="..."`.

Contrato MQTT: tópico `utp92st/jesusmaria/ruido/jm01`, JSON `{"nodo":"JM-01","ubicacion":"...","db":65.2,"ts":"..."}`.

## Docker
```bash
docker build -t ruido-pas .
docker run -p 8501:8501 -e OPENAI_API_KEY=sk-... ruido-pas
```

## CI/CD (GitHub Actions)
```bash
git init && git add . && git commit -m "Proyecto final 92ST"
git branch -M main
git remote add origin https://github.com/<usuario>/ruido-pas.git
git push -u origin main
```
Pestaña **Actions** → workflow "CI - pruebas y build Docker" en verde.
