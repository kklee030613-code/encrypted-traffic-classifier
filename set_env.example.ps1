# Copy to set_env.ps1, put your own key in, then run:  . .\set_env.ps1
# set_env.ps1 is git-ignored. Never commit a real key.
$Env:LLM_PROVIDER        = "openrouter"
$Env:OPENROUTER_API_KEY  = "sk-or-v1-YOUR_KEY_HERE"
$Env:OPENROUTER_MODEL    = "openai/gpt-4o-mini"
$Env:ENABLE_MOCK_LLM     = "false"
$Env:ENABLE_LLM_REPORT   = "true"
$Env:ENABLE_ANOMALY      = "true"
$Env:LLM_REPORT_DB_PATH  = Join-Path (Get-Location) "llm_data\llm_report.db"
$Env:LLM_ANOMALY_DB_PATH = Join-Path (Get-Location) "llm_data\llm_anomaly.db"
