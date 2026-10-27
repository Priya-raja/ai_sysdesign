# servers/smoke_google.py
"""
End-to-end Google test — run from servers/:
    python smoke_google.py

Creates a sheet, writes F1 data, makes it public, emails the link.
NOTE: create_and_publish_sheet is SYNC; send_email is ASYNC.
"""
import asyncio
from mcp_server_google import create_and_publish_sheet, send_email

TARGET = "priazbusiness1990@gmail.com"


async def main():
    print("1) Creating sheet…")

    # ⚠️ create_and_publish_sheet is a regular (sync) function — NO await
    sheet = create_and_publish_sheet(
        title="Smoke Test — F1 Standings",
        values=[
            ["Position", "Driver", "Team", "Points"],
            ["1", "Max Verstappen", "Red Bull", "321"],
            ["2", "Lando Norris", "McLaren", "310"],
            ["3", "Charles Leclerc", "Ferrari", "288"],
        ],
        make_public=True,
    )
    print("   create_and_publish_sheet returned:", sheet)

    if sheet.get("error"):
        print("❌ Sheet creation failed — stopping.")
        return

    url = (
        sheet.get("spreadsheet_url")
        or sheet.get("spreadsheetUrl")
        or (sheet.get("create_response") or {}).get("spreadsheetUrl")
    )
    if not url:
        print("❌ No spreadsheet URL in the result. Keys present:", list(sheet.keys()))
        return
    print("   Sheet URL:", url)

    print(f"\n2) Sending email to {TARGET}…")

    # ⚠️ send_email IS async — keep the await
    mail = await send_email(
        to=TARGET,
        subject="Smoke test — F1 sheet",
        body_text=f"Here is the smoke-test sheet:\n\n{url}",
    )
    print("   send_email returned:", mail)

    if isinstance(mail, dict) and mail.get("id"):
        print(f"\n✅ Done. Email sent (message id {mail['id']}).")
        print(f"   Check {TARGET}")
        print(f"   Sheet: {url}")
    else:
        print("\n⚠️ Email response has no 'id' — check raw output above.")


if __name__ == "__main__":
    asyncio.run(main())