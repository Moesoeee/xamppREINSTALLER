import os
import shutil
import subprocess
import datetime
import urllib.request
import time
import ctypes
import sys
import threading
from itertools import cycle
from colorama import init, Fore, Style

# === INIT ===
init(autoreset=True)

# === CONFIG ===
XAMPP_PATH = r"C:\xampp"
BACKUP_DIR = os.path.expanduser("~/xampp_backup")
MYSQL_USER = "root"
MYSQL_PASSWORD = ""
XAMPP_INSTALLER_URL = "https://sourceforge.net/projects/xampp/files/XAMPP%20Windows/8.0.30/xampp-windows-x64-8.0.30-0-VS16-installer.exe"

# --- Spinner ---
stop_spinner = False
def spinner(message="Bezig..."):
    spinner_cycle = cycle(['|', '/', '-', '\\'])
    while not stop_spinner:
        sys.stdout.write(f"\r{Fore.YELLOW}{message} {next(spinner_cycle)}{Style.RESET_ALL}")
        sys.stdout.flush()
        time.sleep(0.1)
    sys.stdout.write("\r" + " " * (len(message) + 6) + "\r")  # clear line

def run_with_spinner(func, *args, message="Bezig...", **kwargs):
    global stop_spinner
    stop_spinner = False
    t = threading.Thread(target=spinner, args=(message,))
    t.start()
    try:
        result = func(*args, **kwargs)
    finally:
        stop_spinner = True
        t.join()
    return result

# --- Utility functions ---

def force_remove(path):
    """Force remove a file or folder, schedule deletion on reboot if locked."""
    if os.path.isdir(path):
        try:
            shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass
        for root, dirs, files in os.walk(path, topdown=False):
            for name in files:
                try:
                    os.remove(os.path.join(root, name))
                except Exception:
                    ctypes.windll.kernel32.MoveFileExW(os.path.join(root, name), None, 4)
            for name in dirs:
                try:
                    os.rmdir(os.path.join(root, name))
                except Exception:
                    ctypes.windll.kernel32.MoveFileExW(os.path.join(root, name), None, 4)
        try:
            os.rmdir(path)
        except Exception:
            ctypes.windll.kernel32.MoveFileExW(path, None, 4)
    elif os.path.exists(path):
        try:
            os.remove(path)
        except Exception:
            ctypes.windll.kernel32.MoveFileExW(path, None, 4)

def kill_xampp_control():
    print(Fore.CYAN + "[*] Killing xampp-control.exe if running...")
    try:
        subprocess.run(["taskkill", "/f", "/im", "xampp-control.exe"], shell=True)
    except Exception as e:
        print(Fore.RED + "[!] Could not kill xampp-control.exe:", e)

def choose_backup():
    if not os.path.exists(BACKUP_DIR):
        print(Fore.RED + "[!] Geen backups gevonden.")
        return None

    backups = sorted([d for d in os.listdir(BACKUP_DIR)
                     if os.path.isdir(os.path.join(BACKUP_DIR, d))], reverse=True)

    if not backups:
        print(Fore.RED + "[!] Geen backups beschikbaar.")
        return None

    print(Fore.CYAN + "Beschikbare backups:")
    for i, b in enumerate(backups):
        print(Fore.YELLOW + f"{i + 1}" + Fore.WHITE + f": {b}")

    while True:
        choice = input(Fore.CYAN + "Kies een backup nummer: " + Fore.WHITE)
        if choice.isdigit() and 1 <= int(choice) <= len(backups):
            return os.path.join(BACKUP_DIR, backups[int(choice) - 1])
        else:
            print(Fore.RED + "Ongeldige keuze, probeer opnieuw.")

# --- Main functionality ---

def stop_xampp():
    print(Fore.CYAN + "[*] Stoppen van Apache en MySQL services...")
    subprocess.run(["net", "stop", "Apache2.4"], shell=True)
    subprocess.run(["net", "stop", "mysql"], shell=True)
    print(Fore.GREEN + "[+] Services gestopt.")

def make_backup():
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"backup_{timestamp}")
    os.makedirs(backup_path, exist_ok=True)

    print(Fore.CYAN + "[*] Backup maken van htdocs...")
    shutil.copytree(os.path.join(XAMPP_PATH, "htdocs"),
                    os.path.join(backup_path, "htdocs"))

    print(Fore.CYAN + "[*] Backup maken van MySQL databases...")
    dump_file = os.path.join(backup_path, "all_databases.sql")
    with open(dump_file, "w", encoding="utf-8") as f:
        result = subprocess.run([
            os.path.join(XAMPP_PATH, "mysql", "bin", "mysqldump.exe"),
            "-u", MYSQL_USER,
            f"-p{MYSQL_PASSWORD}",
            "--all-databases"
        ], stdout=f, stderr=subprocess.PIPE, text=True)

    if result.returncode != 0:
        print(Fore.RED + "[!] Er is iets misgegaan bij het backuppen van databases:")
        print(Fore.RED + result.stderr)
    else:
        print(Fore.GREEN + f"[+] Backup voltooid in: {backup_path}")

    return backup_path

def uninstall_xampp():
    print(Fore.CYAN + "[*] Verwijderen van huidige XAMPP...")
    kill_xampp_control()
    subprocess.run(["net", "stop", "Apache2.4"], shell=True)
    subprocess.run(["net", "stop", "mysql"], shell=True)

    uninstaller = os.path.join(XAMPP_PATH, "uninstall.exe")
    if os.path.exists(uninstaller):
        run_with_spinner(subprocess.run, [uninstaller, "--mode", "unattended"], shell=True, message="XAMPP verwijderen")
        time.sleep(5)

    for service in ["Apache2.4", "mysql"]:
        subprocess.run(["sc", "delete", service], shell=True)

    if os.path.exists(XAMPP_PATH):
        print(Fore.CYAN + "[*] Force deleting XAMPP directory...")
        force_remove(XAMPP_PATH)

    print(Fore.GREEN + "[+] XAMPP volledig verwijderd.")

def download_xampp():
    installer_path = os.path.join(BACKUP_DIR, "xampp_installer.exe")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    print(Fore.CYAN + "[*] Download XAMPP...")
    run_with_spinner(urllib.request.urlretrieve, XAMPP_INSTALLER_URL, installer_path, message="XAMPP downloaden")
    print(Fore.GREEN + f"[+] XAMPP installer gedownload: {installer_path}")
    return installer_path

def install_xampp(installer_path):
    print(Fore.CYAN + "[*] Installeren van XAMPP (silent mode)...")
    run_with_spinner(subprocess.run, [installer_path, "--mode", "unattended", "--unattendedmodeui", "none"],
                     shell=True, message="XAMPP installeren")
    print(Fore.GREEN + "[+] XAMPP geïnstalleerd.")

def restore_backup(backup_path):
    htdocs_path = os.path.join(XAMPP_PATH, "htdocs")

    if os.path.exists(htdocs_path):
        print(Fore.CYAN + "[*] Verwijderen van oude htdocs...")
        force_remove(htdocs_path)

    os.makedirs(htdocs_path, exist_ok=True)

    print(Fore.CYAN + "[*] Restore htdocs...")
    for item in os.listdir(os.path.join(backup_path, "htdocs")):
        s = os.path.join(backup_path, "htdocs", item)
        d = os.path.join(htdocs_path, item)
        if os.path.isdir(s):
            shutil.copytree(s, d)
        else:
            shutil.copy2(s, d)

    print(Fore.CYAN + "[*] Start MySQL service...")
    subprocess.run(["net", "start", "mysql"], shell=True)
    time.sleep(5)

    dump_file = os.path.join(backup_path, "all_databases.sql")
    if os.path.exists(dump_file):
        print(Fore.CYAN + "[*] Restore databases...")
        cmd = f'"{os.path.join(XAMPP_PATH, "mysql", "bin", "mysql.exe")}" -u {MYSQL_USER} -p{MYSQL_PASSWORD} < "{dump_file}"'
        run_with_spinner(subprocess.run, cmd, shell=True, message="Databases herstellen")
        print(Fore.GREEN + "[+] Databases hersteld.")
    else:
        print(Fore.RED + "[!] Geen database dump gevonden in backup.")

    print(Fore.GREEN + "[+] Restore compleet.")

# --- Main menu ---
def main_menu():
    os.system("cls")
    print(Fore.MAGENTA + "═" * 45)
    print(Fore.WHITE + Style.BRIGHT + "        🔧 XAMPP Reinstall Tool 🔧")
    print(Fore.MAGENTA + "═" * 45)
    print(Fore.YELLOW + "1" + Fore.WHITE + " = Stop XAMPP")
    print(Fore.YELLOW + "2" + Fore.WHITE + " = Backup maken")
    print(Fore.YELLOW + "3" + Fore.WHITE + " = Verwijder huidige XAMPP")
    print(Fore.YELLOW + "4" + Fore.WHITE + " = Download + Install XAMPP")
    print(Fore.YELLOW + "5" + Fore.WHITE + " = Restore backup")
    print(Fore.YELLOW + "0" + Fore.WHITE + " = Afsluiten")
    print(Fore.MAGENTA + "═" * 45)

if __name__ == "__main__":
    while True:
        main_menu()
        choice = input(Fore.CYAN + "Kies een optie: " + Fore.WHITE)

        if choice == "1":
            stop_xampp()
        elif choice == "2":
            make_backup()
        elif choice == "3":
            uninstall_xampp()
        elif choice == "4":
            path = download_xampp()
            install_xampp(path)
        elif choice == "5":
            backup_folder = choose_backup()
            if backup_folder:
                restore_backup(backup_folder)
        elif choice == "0":
            print(Fore.CYAN + "Programma afgesloten.")
            break
        else:
            print(Fore.RED + "Ongeldige keuze!")

        input(Fore.YELLOW + "\nDruk op Enter om terug te gaan naar menu...")
