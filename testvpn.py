import requests
import time
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from tabulate import tabulate

API_URL = "https://api.ipapi.is?q={}"

def extract_ip(line):
    """Haalt alleen het IP-gedeelte eruit (verwijdert :poort)"""
    line = line.strip()
    if not line or line.startswith("#"):  # negeer lege regels en comments
        return None
    # Verwijder poort als aanwezig (alles na eerste :)
    if ':' in line:
        ip = line.split(':', 1)[0].strip()
    else:
        ip = line.strip()
    return ip

def check_ip(ip):
    try:
        response = requests.get(API_URL.format(ip), timeout=10)
        if response.status_code != 200:
            return {"ip": ip, "error": f"HTTP {response.status_code}"}
        
        data = response.json()
        
        is_vpn = data.get("is_vpn", False)
        is_datacenter = data.get("is_datacenter", False)
        is_proxy = data.get("is_proxy", False)
        is_tor = data.get("is_tor", False)
        
        company = data.get("company", {})
        company_name = company.get("name", "Unknown")
        company_type = company.get("type", "unknown")
        
        if is_vpn:
            conclusion = "VPN"
        elif is_datacenter or company_type == "hosting":
            conclusion = "Datacenter / Hosting"
        elif is_proxy:
            conclusion = "Proxy"
        elif company_type == "isp":
            conclusion = "Waarschijnlijk residentieel (ISP)"
        else:
            conclusion = "Onbekend / Gemengd"
        
        return {
            "ip": ip,
            "vpn": is_vpn,
            "datacenter": is_datacenter,
            "proxy": is_proxy,
            "tor": is_tor,
            "company": company_name,
            "type": company_type,
            "conclusion": conclusion
        }
        
    except Exception as e:
        return {"ip": ip, "error": str(e)}

def main():
    # === Bestandsnaam (aan te passen) ===
    filename = "ips.txt"   # <--- verander dit naar jouw bestandsnaam
    
    try:
        with open(filename, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Fout: Bestand '{filename}' niet gevonden!")
        print("Maak een bestand genaamd ips.txt met 1 IP per regel.")
        sys.exit(1)
    
    # IPs opschonen en ontdubbelen
    ips = []
    for line in lines:
        ip = extract_ip(line)
        if ip:
            ips.append(ip)
    
    # Ontdubbel (behoud volgorde)
    ips = list(dict.fromkeys(ips))
    
    print(f"Controleer {len(ips)} unieke IPs uit {filename}...\n")
    
    if not ips:
        print("Geen geldige IPs gevonden in het bestand.")
        return
    
    results = []
    with ThreadPoolExecutor(max_workers=8) as executor:
        future_to_ip = {executor.submit(check_ip, ip): ip for ip in ips}
        for future in as_completed(future_to_ip):
            result = future.result()
            results.append(result)
            time.sleep(0.15)  # beleefd naar de API
    
    # Sorteer en toon
    results.sort(key=lambda x: x.get("conclusion", ""))
    
    table = []
    for r in results:
        if "error" in r:
            table.append([r["ip"], "ERROR", r["error"]])
        else:
            table.append([
                r["ip"],
                "✓" if r["vpn"] else "✗",
                "✓" if r["datacenter"] else "✗",
                r["company"][:35],
                r["type"],
                r["conclusion"]
            ])
    
    print(tabulate(table, 
                   headers=["IP", "VPN", "Datacenter", "Company", "Type", "Conclusie"],
                   tablefmt="grid"))
    
    # Opslaan als CSV
    with open("ip_analysis.csv", "w", encoding="utf-8") as f:
        f.write("ip,vpn,datacenter,proxy,tor,company,type,conclusion\n")
        for r in results:
            if "error" not in r:
                f.write(f"{r['ip']},{r['vpn']},{r['datacenter']},{r['proxy']},{r['tor']},"
                        f"\"{r['company']}\",{r['type']},{r['conclusion']}\n")
    
    print(f"\nResultaten opgeslagen in ip_analysis.csv")

if __name__ == "__main__":
    main()
