# **IP2Mikrotik Sync**

Pull IP addresses from multiple MySQL databases and automatically sync
them into a MikroTik **address-list**, with automatic cleanup, Telegram
notifications, and whitelist/restricted logic.

## ✨ Features

-   🔄 Pull IP addresses from **multiple MySQL databases**
-   🔗 Push new IPs into MikroTik **address-list** (default:
    `whitelist`)
-   🧹 Automatically remove IPs from `restricted` list if they appear in
    the whitelist source
-   🛡 Validate IP format before syncing
-   📝 Add comments and timeout to address-list entries
-   📢 Send Telegram notifications for added/removed/invalid IPs
-   🗃 Environment-based DB configuration (supports unlimited databases)
-   🧾 Logging to `/var/log/ip2mtk.log`

## 📁 Project Structure

    ip2mikrotik/
    ├── ip2mtk.py
    ├── .env
    └── README.md

## ⚙️ Requirements

### Python Packages

Install dependencies:

``` bash
pip install routeros-api mysql-connector-python python-dotenv requests
```

### MikroTik

-   API service must be enabled (`/ip service enable api`)
-   API port open (default: **8728**)

## 🧩 Environment Variables

Create a `.env` file:

``` ini
# === MikroTik ===
MT_HOST=192.168.88.1
MT_USER=admin
MT_PASS=yourpassword
MT_LIST=whitelist
IP_TIMEOUT=12h

# === Telegram (optional) ===
BOT_TOKEN=xxxxx:yyyyyyyyyyyyyyyy
CHAT_ID=123456789

# === Databases ===
DB_NAMES=DB1,DB2

DB1_HOST=10.0.0.1
DB1_USER=root
DB1_PASS=password
DB1_NAME=network
DB1_PORT=3306

DB2_HOST=10.0.0.2
DB2_USER=root
DB2_PASS=password
DB2_NAME=isp
DB2_PORT=3306
```

## 🔍 How It Works

### 1. Fetch rows from each database:

``` sql
SELECT SN AS id,
       City AS ip_address,
       CONCAT(SN, '(', Alias, ')') AS reason,
       Alias AS alias
FROM devices
WHERE DelTag = 0 AND trim(City) != ''
```

### 2. For each IP:

-   Validate IP format\
-   If in **restricted** → remove from restricted\
-   If not in whitelist:
    -   Add to target list (default `whitelist`)
    -   Set comment + timeout
    -   Log + send Telegram message

## ▶️ Running Manually

``` bash
python3 ip2mtk.py
```

## 🖥 Running as a Cronjob

Every 5 minutes:

``` bash
*/5 * * * * /usr/bin/python3 /path/to/ip2mtk.py
```

## 📜 Logging

Logs are stored at:

    /var/log/ip2mtk.log

## 🐛 Error Handling

-   Logs all exceptions\
-   Sends Telegram alert on DB sync failure\
-   Skips invalid IPs\
-   Does not crash if one DB fails

## 🤝 Contributing

Pull requests are welcome.

## 📝 License

MIT License.
