import os
import json
import keyring
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# Configuration
SCOPES = ["https://www.googleapis.com/auth/tasks"]

def get_auth_tokens(client_id, client_secret):
    """
    Initiates the interactive OAuth 2.0 flow.
    """
    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    # Using run_local_server() will find an available port and handle the redirect.
    # Note: Even if 'http://localhost' is listed in JSON, the library handles dynamic ports.
    creds = flow.run_local_server(port=0)
    
    return {
        "access_token": creds.token,
        "refresh_token": creds.refresh_token,
        "expiry": creds.expiry.isoformat() if creds.expiry else None
    }

def save_tokens(client_id, tokens):
    service_name = f"mcp-google-tasks-{client_id}"
    keyring.set_password(service_name, "access_token", tokens.get("access_token"))
    if tokens.get("refresh_token"):
        keyring.set_password(service_name, "refresh_token", tokens["refresh_token"])
    print("Tokens saved securely in keyring.")

def get_saved_tokens(client_id):
    service_name = f"mcp-google-tasks-{client_id}"
    access = keyring.get_password(service_name, "access_token")
    refresh = keyring.get_password(service_name, "refresh_token")
    if access and refresh:
        return {"access_token": access, "refresh_token": refresh}
    return None

def refresh_access_token(client_id, client_secret, refresh_token):
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
        token_uri="https://oauth2.googleapis.com/token"
    )
    creds.refresh(Request())
    
    tokens = {
        "access_token": creds.token,
        "refresh_token": creds.refresh_token, # Might stay the same
    }
    save_tokens(client_id, tokens)
    return tokens.get("access_token")

if __name__ == "__main__":
    import dotenv
    dotenv.load_dotenv()
    cid = os.getenv("GOOGLE_CLIENT_ID")
    csc = os.getenv("GOOGLE_CLIENT_SECRET")
    if cid and csc:
        tokens = get_auth_tokens(cid, csc)
        save_tokens(cid, tokens)
        print("Auth process complete.")
    else:
        print("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env first.")
