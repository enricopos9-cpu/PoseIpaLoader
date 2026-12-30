<p align="center"><img src="pose.png" alt="Pose" width="104"></p>

# Pose's Ipa Loader

**A Windows desktop app for managing IPA files, installing your own iOS apps and tracking renewals.** Made by EnricoPos.

[Download the Windows x64 setup](https://github.com/enricopos9-cpu/PoseIpaLoader/releases/latest/download/Pose-Ipa-Loader-Setup-1.1-x64.exe) · [Guida in italiano](docs/Guida.md) · [Release notes and checksums](https://github.com/enricopos9-cpu/PoseIpaLoader/releases)

![Pose's Ipa Loader showing the device panel with simulated iPhone data](docs/preview.png)

## Quick start

1. Use Windows 10 or 11 x64 with [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k) and the [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).
2. Download the installer from Releases and compare its SHA-256 with the published checksum. The installer is **not code-signed**. Setup runs for the current Windows user and needs internet access to install the pinned Python dependencies from PyPI. No separate Python installation is required.
3. Open Pose from the desktop or Start menu. Connect your iPhone or iPad by USB, unlock it and trust the PC.
4. For [PoseStore](https://github.com/enricopos9-cpu/PoseStore), sign in under **Account**, choose your device and select **Install PoseStore**. Loader retrieves the unsigned IPA from its public GitHub release when available and verifies its SHA-256 before signing. Other apps work as follows.
5. Choose an IPA or drag it into the window. Check its bundle ID and version. Only use packages you trust and are entitled to install.
6. For a package already signed for your device, turn off **Sign with Apple**. Otherwise, sign in under **Account**, choose whether to enable automatic renewal, then select **Install**.

## What you can do

- View the model, OS version, battery level and free space when the device reports them.
- Browse installed user apps, locally imported packages and recent activity. App icons and provisioning profile dates are shown when available. Free slots are estimates.
- Enable Wi-Fi connections after USB pairing. Wireless detection depends on the Apple device service and the local network.
- Renew individual managed apps, check your saved session and minimize the app to the notification area.
- Choose a light, dark or system theme. English, Italian, Spanish, French, German and Portuguese are included.

## What to expect from v1.1

This is an experimental release. Local automated tests cover package inspection, profile matching, storage, renewal logic and UI flows. Compatibility across all devices, account types and iOS releases has not been established. A saved account does not guarantee a valid session. Pose cannot override Apple's signing limits.

When enabled after a successful installation, a per-user background worker attempts renewal after 72 hours and retries failures after an hour. Keep the PC on, your Windows session signed in and the device reachable. Retain the original IPA at the same path. A changed file, expired session, certificate limit or interactive Apple prompt may require your attention. Disable all renewals before changing accounts or uninstalling.

## Privacy and storage

- Pose serves its UI on the Windows loopback interface. [isidecli](https://github.com/nab138/isideload) handles Apple login and signing. The included version uses the external Anisette service at `ani.iloader.app`. The password is passed to the login process through its environment. Session information is saved through Windows Credential Manager.
- The library, history, device references, local profile photos and settings live under `%LOCALAPPDATA%\PoseIpaLoader`. Dragged files are copied into Imports. Files chosen with the picker are referenced in place.
- Uninstall from Windows Settings → Apps. Your data folder and saved Apple session are retained. To remove the session, sign out in Pose first.
- No update server is configured by default. See [the configuration guide](docs/Guida.md) for optional version notices. Pose never silently runs a downloaded update.
- When reporting issues, redact email addresses, UDIDs, credentials and pairing information. Do not upload personal IPAs or provisioning profiles.

## Build from source

Use a clean checkout, Windows x64, Visual Studio C++ Build Tools, Rust stable, .NET Framework 4.8 and [Inno Setup 6](https://jrsoftware.org/isinfo.php). The installer script checks the hashes of the Python runtime, pip and WebView2 SDK downloads. Build the signing helper separately from the pinned upstream revision.

```powershell
git clone https://github.com/enricopos9-cpu/PoseIpaLoader.git
Set-Location PoseIpaLoader
git clone https://github.com/nab138/isideload.git build/isideload
git -C build/isideload checkout 53968d3052fca3ea4696ac99227e2c88daccea6f
cargo build --manifest-path build/isideload/Cargo.toml --release --locked -p isidecli
Copy-Item build/isideload/target/release/isidecli.exe .
.\installer\build.ps1 -Compiler "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
```

The installer is written to `dist`. For development with Python 3.14 x64, create the environment and run the test suite.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest
.\Avvia.cmd
```

The development launcher uses a local browser if the Windows host has not been built. The desktop installer ships the native WebView2 host.

## Credits and license

Pose's original code is provided under the [MIT license](LICENSE). Third-party components retain their respective licenses, including [PoseStore and ZIPFoundation](LICENSE-PoseStore.txt), [isideload](LICENSE-isidecli.txt), [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [Python](https://www.python.org/), [Microsoft WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) and [Inno Setup](https://jrsoftware.org/). This project is independent of Apple and Microsoft.

## Installazione di PoseStore

Collega il dispositivo, apri **Account** e accedi ad Apple. In **Dispositivo** scegli l’iPhone o iPad e premi **Installa PoseStore**. Il pulsante richiede la release pubblica PoseStore 0.8.2 e iOS 17 o successivo. Puoi attivare il rinnovo automatico prima dell’installazione. Al primo uso il Loader cerca la release su GitHub e ne conserva una copia locale. GitHub CLI non serve.

Il Loader verifica SHA-256 e identificativo, poi conserva la copia in %LOCALAPPDATA%\PoseIpaLoader\PoseStore per i rinnovi. Per la firma sono necessari i servizi Apple e il motore indicato sopra.

## Importazione USB da PoseStore 0.6

Dopo **Prepara per Windows** su iPhone seleziona il dispositivo collegato via USB e premi **Importa da PoseStore** nel Loader. Il comando usa solo i documenti condivisi di PoseStore. Seleziona la copia e verifica che ID e versione siano quelli attesi. Il Loader controlla l’impronta, importa la copia e attende il comando **Installa**. Non elimina file dal dispositivo. Il trasferimento richiede un dispositivo sbloccato e un PC già autorizzato. In alternativa salva la copia usando Dispositivi Apple.


## Richieste di rinnovo da PoseStore 0.7

Con il dispositivo selezionato e collegato via USB apri **Rinnovi → Richieste PoseStore**. Il Loader confronta gli identificativi e gli orari delle richieste con la cronologia locale del dispositivo. Per le app già gestite puoi confermare il rinnovo della copia nota al PC. Se l’app manca dalla cronologia, importala e installala dal Loader. La lettura non avvia installazioni. Il riepilogo di Controlla ora separa i rinnovi riusciti, i dispositivi assenti e gli errori. Le azioni suggerite permettono di riaprire l’account, la diagnostica o la selezione del file.
