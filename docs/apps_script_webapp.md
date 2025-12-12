# Apps Script Web App (Sheets Logger)

Use this snippet in the Sheet bound script (Extensions → Apps Script), adjust `SHEET_TAB` if different. Deploy as Web App: Execute as “Me”, access “Anyone with link”.

```javascript
const SHEET_ID = '1N9cq7DXIx7YiTy3_U5xMZlHqnM81lLwo3PWVPg3D1dw';
const SHEET_TAB = 'log';
const APP_KEY = 'replace-with-generated-key';

function doPost(e) {
  try {
    const params = e.parameter || {};
    if (!params.key || params.key !== APP_KEY) {
      return ContentService.createTextOutput('Unauthorized').setMimeType(ContentService.MimeType.TEXT);
    }

    const payload = JSON.parse(e.postData.contents || '{}');
    const required = ['Scheda','Settimana','Giorno','Data','Esercizio','Serie','Ripetizioni','Peso','RPE','Note'];
    const missing = required.filter(k => !(k in payload));
    if (missing.length) {
      return ContentService.createTextOutput('Missing: ' + missing.join(', ')).setMimeType(ContentService.MimeType.TEXT);
    }

    const sheet = SpreadsheetApp.openById(SHEET_ID).getSheetByName(SHEET_TAB);
    sheet.appendRow(required.map(k => payload[k]));
    return ContentService.createTextOutput('OK').setMimeType(ContentService.MimeType.TEXT);
  } catch (err) {
    return ContentService.createTextOutput('Error: ' + err).setMimeType(ContentService.MimeType.TEXT);
  }
}
```

Deployment steps:
- Save the script, set `APP_KEY` to match the bot config.
- Deploy → New deployment → Web app → Execute as “Me”, Who has access: “Anyone with link”.
- Copy the Web App URL; place it in `APP_SCRIPT_URL` (config/.env).

Bot-side call pattern (later):
- POST JSON to `APP_SCRIPT_URL?key=APP_KEY` with the required fields above.
