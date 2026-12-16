# Checklist de Publicação — Perfil GitHub `@M0nroi`

## 1. Criar o repositório especial de perfil
1. No GitHub, crie um repositório **público** chamado exatamente **`M0nroi`** (em `https://github.com/M0nroi/M0nroi`).
2. Publique este diretório:
   ```powershell
   Set-Location 'C:\Users\Administrator\.gemini\antigravity\scratch\M0nroi'
   git init -b main
   git add .
   git commit -m "feat: custom animated SVG telemetry profile"
   git remote add origin https://github.com/M0nroi/M0nroi.git
   git push -u origin main
   ```
3. No repositório `M0nroi/M0nroi`, abra a aba **Actions** e clique em **Run workflow** em:
   - `Update Profile Telemetry SVGs` (atualiza suas métricas todo dia automaticamente)
   - `Generate Contribution Snake` (cria a branch `output`; depois descomente o bloco da snake no `README.md`).

## 2. Configurações do perfil público (`github.com/settings/profile`)
Hoje sua conta `@M0nroi` está com bio, site e localização vazios. Sugestão pronta:
- **Name:** `Gabriel Lima Monroi`
- **Bio:** `Software Engineer · Real-Time Systems, 3D WebGL & Intelligent Automation`
- **Website:** `https://www.linkedin.com/in/gabriel-lima-monroi-7344a393/`
- **Location:** `Brasil` (ou sua cidade/estado exato)

## 3. Otimizar o repositório público `M0nroi/flight-monitor` (hoje sem descrição nem topics)
- **Description:** `Real-time flight fare monitor with direct Protobuf queries, flexible date ranges, smart routing, Turso DB & Telegram/Discord alerts.`
- **Website:** `https://huggingface.co/spaces/monroi/flight-monitor`
- **Topics:** `typescript`, `python`, `protobuf`, `flight-tracker`, `automation`, `docker`, `turso`, `telegram-bot`, `discord-webhook`
- Fixe (**Pin**) `flight-monitor` (e outros projetos públicos que você quiser liberar) no topo do perfil!

## 4. Personalizar com dados do LinkedIn
Edite `profile.config.json` (cargo atual, headline, projetos, certificações) e rode:
```powershell
python scripts/render_profile.py
```
Todos os 10 SVGs (Dark + Light) serão regenerados instantaneamente.
