# Final local Vobiz demo

1. Connect the laptop to reliable internet. Open PowerShell.
2. Run:

   ```powershell
   cd C:\Projects\OMNIVOICE
   .\demo.ps1 -Reset
   ```

3. Wait for **OMNIVOICE DEMO READY**. The script opens the Operations Console. If Vobiz credentials are available and its existing OmniVoice application matches the registered line, the script updates the Answer URL through Vobiz's [documented application API](https://www.vobiz.ai/docs/applications/update-application) and verifies it. Otherwise it copies the protected URL to the clipboard: paste it into the Vobiz application's **Primary Answer URL** field, set **POST**, and save. Never paste the URL into chat or slides.
4. Open the presentation and manually call the registered Vobiz number. Ask “What is OmniVoice?” and “What languages do you support?” For lead lookup, give the synthetic reference **DEMO-ALPHA-001**. Booking is optional and requires an explicit “Yes” after the agent asks for confirmation.

Check with `.\demo-status.ps1`; stop only launcher-owned processes with `.\demo-stop.ps1`. A busy port 8000 is left untouched and the actual local Console port is printed. Cloudflare Quick Tunnel hostnames change on restart, so run the launcher again before each demo. `-Reset` preserves the Vobiz line and historical calls. If a prior booking exists, it archives only the marked demo's booking and slot evidence under ignored `logs/demo/archives/`, verifies the archive, then clears the booking and replaces its synthetic slots. No command places a paid call.
