#!/usr/bin/env python3
"""
Pull IPs from multiple MySQL databases, push to MikroTik address-list.
"""
from routeros_api import RouterOsApiPool
import mysql.connector, os, logging, sys, ipaddress, requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# === MikroTik settings ===================================================
MT_HOST = os.getenv("MT_HOST")
MT_USER = os.getenv("MT_USER")
MT_PASS = os.getenv("MT_PASS")
MT_LIST = os.getenv("MT_LIST", "whitelist")
IP_TIMEOUT = os.getenv("IP_TIMEOUT", "12h")
# =========================================================================

LOG_FILE = "/var/log/ip2mtk.log"
logging.basicConfig(filename=LOG_FILE,
                    level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

# === Build list of DB configs from environment ===========================
def build_db_list():
    names = os.getenv("DB_NAMES", "").split(",")
    cfgs = []
    for n in filter(None, [x.strip() for x in names]):
        cfgs.append({
            "prefix": n,
            "conf": {
                "host":     os.getenv(f"{n}_HOST"),
                "user":     os.getenv(f"{n}_USER"),
                "password": os.getenv(f"{n}_PASS"),
                "database": os.getenv(f"{n}_NAME"),
                "port": int(os.getenv(f"{n}_PORT", 3306)),
            }
        })
    return cfgs

DB_LIST = build_db_list()
if not DB_LIST:
    logging.error("DB_NAMES empty - nothing to do.")
    sys.exit(1)

# === MikroTik API pool (single connection reused) ========================
api_pool = RouterOsApiPool(MT_HOST, username=MT_USER, password=MT_PASS,
                           port=8728, use_ssl=False, plaintext_login=True)
api = api_pool.get_api()
addrlist = api.get_resource('/ip/firewall/address-list')

def refresh_existing_set():
    return {e["address"] for e in addrlist.get(list=MT_LIST)}

def refresh_restricted_set():
    return {e["address"] for e in addrlist.get(list="restricted")}

# === Main helpers ========================================================
def is_valid_ip(ip):
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False

def fetch_new_ips(db_conf):
    conn = mysql.connector.connect(**db_conf)
    cur = conn.cursor()
    cur.execute("""
        SELECT SN AS id, City AS ip_address, 
          CONCAT(SN, '(', Alias, ')') AS reason,
          Alias AS alias
          FROM devices
         WHERE DelTag = 0 AND trim(City) != ''
    """)
    rows = cur.fetchall()
    return rows

def remove_from_restricted(ip):
    for entry in addrlist.get(list="restricted", address=ip):
        addrlist.remove(id=entry["id"])
        print(f"Removed {ip} from restricted")
        logging.info(f"Removed {ip} from restricted")
        send_telegram(f"Removed {ip} ({alias}) from restricted list")

def push_to_mikrotik(rows, existing, restricted):
    updated = False
    for _id, ip, reason, alias in rows:
        if not is_valid_ip(ip):
            logging.warning(f"Invalid IP skipped: {ip}")
            send_telegram(f"Invalid IP skipped: {ip} ({alias})")
            continue
        if ip in restricted:
            remove_from_restricted(ip)
            restricted.remove(ip)
        if ip in existing:
            print(f"Checking IP: {ip} - Existing: {ip in existing}")
            continue
        entry = {
            "list": MT_LIST,
            "address": ip,
            "comment": (reason or "auto-added")[:255],
            "timeout": IP_TIMEOUT
        }
        addrlist.add(**entry)
        existing.add(ip)
        updated = True
        print(f"Added {ip}")
        logging.info(f"Added {ip}")
        send_telegram(f"Added {ip} ({alias}) to whitelist")
    return updated

def send_telegram(message):
    token = os.getenv("BOT_TOKEN")
    chat_id = os.getenv("CHAT_ID")
    if not token or not chat_id:
        print("Telegram config missing")
        return
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        data = {"chat_id": chat_id, "text": message}
        requests.post(url, data=data)
    except Exception as e:
        print(f"Telegram send failed: {e}")

# === Orchestrate all databases ===========================================
def main():
    existing = refresh_existing_set()
    restricted = refresh_restricted_set()
    for db in DB_LIST:
        print(f"Processing database: {db['prefix']}")
        try:
            rows = fetch_new_ips(db["conf"])
            print(f"{db['prefix']}: fetched {len(rows)} rows")
            if rows:
                push_to_mikrotik(rows, existing, restricted)
                print(f"{db['prefix']}: synced {len(rows)} rows")
                logging.info(f"{db['prefix']}: synced {len(rows)} rows")
        except Exception as e:
            print(f"{db['prefix']}: sync failed - {e}")
            logging.exception(f"{db['prefix']}: sync failed - {e}")
            send_telegram(f"{db['prefix']}: sync failed - {e}")

if __name__ == "__main__":
    main()