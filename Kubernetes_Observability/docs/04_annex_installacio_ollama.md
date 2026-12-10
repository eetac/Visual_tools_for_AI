# Instal·lació i configuració d'Ollama

Ollama s'instal·la al sistema host, fora de Kubernetes. Això permet aprofitar l'acceleració disponible a cada equip, sense incorporar els pesos del model a les imatges Docker.

**macOS.** Descarregar l'aplicació de https://ollama.com/download, instal·lar-la a Applications i obrir-la. Opcionalment, amb Homebrew: `brew install --cask ollama`.

```bash
open -a Ollama
```

**Linux.** Seguir https://docs.ollama.com/linux. L'instal·lador oficial és:

```bash
curl -fsSL https://ollama.com/install.sh -o ollama-install.sh
# Revisar l'script abans d'executar-lo.
sh ollama-install.sh
sudo systemctl start ollama
systemctl status ollama --no-pager
```

Si s'ha fet una instal·lació manual sense servei systemd, executar `ollama serve` en una terminal separada. No arrencar-lo una segona vegada si el servidor ja respon.

**Windows.** Descarregar i executar l'instal·lador oficial de https://ollama.com/download/windows, o utilitzar PowerShell:

```powershell
winget search Ollama
winget install -e --id Ollama.Ollama
```

Obrir Ollama des del menú Inici. Si no s'executa com a aplicació, es pot utilitzar `ollama serve` en una terminal separada quan el port 11434 estigui lliure. No iniciar dos servidors al mateix port. Obrir una terminal nova si encara no es reconeix l'ordre.

**Tots els sistemes.** Descarregar el model utilitzat a la pràctica:

```bash
ollama --version
ollama pull qwen3.5:9b
ollama list
ollama run qwen3.5:9b
```

Provar el model amb una pregunta senzilla i sortir de la sessió interactiva amb `/bye`. El servidor Ollama continua disponible. Comprovar l'API local:

**macOS i Linux (zsh/bash)**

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

`ollama list` mostra els models instal·lats al disc i `ollama ps` mostra els models carregats en memòria en aquell moment. Són informacions diferents.

Des del sistema host es consulta `localhost:11434`. Des dels Pods, `localhost` faria referència al mateix Pod, no al sistema host. Per això, en Docker Desktop es fa servir `http://host.docker.internal:11434`. Si no és accessible, comprovar la connectivitat i la configuració d'escolta d'Ollama. No s'ha d'exposar una API d'Ollama sense autenticació a una xarxa no fiable. Qualsevol canvi d'interfície d'escolta ha de limitar-se a l'entorn local controlat.

Primer provar la connectivitat des del contenidor a [l'apartat 4.2 del manual](04_python_agent.md#42-exemple-2-primer-agent-amb-langchain-i-langgraph). Si falla però l'API local respon, verificar DNS, firewall i l'adreça d'escolta d'Ollama. Docker Desktop proporciona host.docker.internal, però l'accés a un procés que només escolta a loopback pot dependre del sistema i del backend. Si és necessari canviar OLLAMA_HOST, fer-ho només en una xarxa de laboratori controlada i restringir el port 11434 al trànsit del clúster local. Consultar https://docs.ollama.com/faq abans de canviar l'adreça. No desactivar el tallafoc ni publicar el port a Internet. Si s'ha verificat que cal acceptar connexions de la VM de Docker Desktop, i el tallafoc ja restringeix l'accés al port 11434 a la xarxa local del laboratori, es pot configurar de la manera següent. El valor 0.0.0.0 escolta a totes les interfícies IPv4: no utilitzar-lo sense aquesta restricció.

**macOS (només si és necessari):**

```bash
launchctl setenv OLLAMA_HOST "0.0.0.0:11434"
```

Tancar completament Ollama i tornar-lo a obrir amb `open -a Ollama`. Per recuperar el valor per defecte, executar `launchctl unsetenv OLLAMA_HOST` i reiniciar l'aplicació.

**Linux amb systemd (només si és necessari):**

```bash
sudo systemctl edit ollama
```

Afegir al fitxer de configuració del servei:

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
```

Desar i reiniciar:

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

Per desfer el canvi, eliminar només la línia afegida amb systemctl edit i reiniciar el servei.

**Windows (només si és necessari):**

```powershell
[Environment]::SetEnvironmentVariable('OLLAMA_HOST', '0.0.0.0:11434', 'User')
```

Tancar Ollama des de la safata del sistema i tornar-lo a obrir des del menú Inici. Per desfer el canvi, eliminar aquesta variable d'entorn d'usuari amb `[Environment]::SetEnvironmentVariable('OLLAMA_HOST', $null, 'User')` i reiniciar Ollama. Repetir la prova de connectivitat abans de continuar.
