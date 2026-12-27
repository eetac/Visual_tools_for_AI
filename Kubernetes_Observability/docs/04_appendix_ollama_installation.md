# Installation and configuration of Ollama

Ollama is installed on the host system, outside of Kubernetes. This makes it possible to take advantage of the acceleration available on each team, without incorporating the model weights into the Docker images.

**macOS.** Download the app from https://ollama.com/download, install it in Applications and open it. Optionally, with Homebrew: `brew install --cask ollama`.

```bash
open -a Ollama
```

**Linux.** Follow https://docs.ollama.com/linux. The official installer is:

```bash
curl -fsSL https://ollama.com/install.sh -o ollama-install.sh
# Review the script before running it.
sh ollama-install.sh
sudo systemctl start ollama
systemctl status ollama --no-pager
```

If a manual installation was done without the systemd service, run `ollama serve` in a separate terminal. Do not boot it a second time if the server is already responding.

**Windows.** Download and run the official https://ollama.com/download/windows, installer or use PowerShell:

```powershell
winget search Ollama
winget install -e --id Ollama.Ollama
```

Open Ollama from the Start menu. If not running as an application, `ollama serve` can be used in a separate terminal when port 11434 is free. Do not start two servers on the same port. Open a new terminal if the command is still not recognized.

**All systems.** Download the model used in practice:

```bash
ollama --version
ollama pull qwen3.5:9b
ollama list
ollama run qwen3.5:9b
```

Test the model with a simple question and exit the interactive session with `/bye`. The Ollama server is still available. Check the local API:

**macOS and Linux (zsh/bash)**

```bash
curl -sS http://localhost:11434/api/tags | python3 -m json.tool
ollama ps
```

**Windows (PowerShell 7)**

```powershell
Invoke-RestMethod http://localhost:11434/api/tags |
  ConvertTo-Json -Depth 20
ollama ps
```

`ollama list` shows the models installed on disk and `ollama ps` shows the models currently loaded into memory. They are different information.

`localhost:11434` is queried from the host system. From Pods, `localhost` would refer to Pod itself, not the host system. Therefore, `http://host.docker.internal:11434` is used in Docker Desktop. If not accessible, check Ollama connectivity and listening settings. An unauthenticated API of Ollama should not be exposed to an untrusted network. Any listening interface changes should be limited to the local controlled environment.

First test the connectivity from the container in [section 4.2 of the manual](04_python_agent.md#42-example-2-first-agent-with-langchain-and-langgraph). If it fails but the local API is responding, verify DNS, firewall and listening address of Ollama. Docker Desktop provides host.docker.internal, but access to a loopback-only listening process may depend on the system and the backend. If it is necessary to change OLLAMA_HOST, do so only on a controlled lab network and restrict port 11434 to local cluster traffic. Consult https://docs.ollama.com/faq before changing address. Do not disable the firewall or publish the port to the Internet. If it has been verified that you need to accept connections from the Docker Desktop VM, and the firewall is already restricting access to port 11434 on the lab's local network, it can be configured as follows. The value 0.0.0.0 listens on all IPv4 interfaces - do not use without this restriction.

**macOS (only if required):**

```bash
launchctl setenv OLLAMA_HOST "0.0.0.0:11434"
```

Close Ollama completely and reopen with `open -a Ollama`. To restore the default value, run `launchctl unsetenv OLLAMA_HOST` and restart the application.

**Linux with systemd (only if needed):**

```bash
sudo systemctl edit ollama
```

Add to service configuration file:

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
```

Save and restart:

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

To undo the change, remove only the line added with systemctl edit and restart the service.

**Windows (only if required):**

```powershell
[Environment]::SetEnvironmentVariable('OLLAMA_HOST', '0.0.0.0:11434', 'User')
```

Close Ollama from the system tray and reopen it from the Start menu. To undo the change, remove this user environment variable with `[Environment]::SetEnvironmentVariable('OLLAMA_HOST', $null, 'User')` and restart Ollama. Repeat the connectivity test before continuing.
