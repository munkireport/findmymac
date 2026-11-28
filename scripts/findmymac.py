#!/usr/local/munkireport/munkireport-python3

import subprocess
import os
import sys
import platform
import re
import sqlite3
import shutil
import tempfile
import plistlib

sys.path.insert(0, '/usr/local/munkireport')

from munkilib import FoundationPlist

def get_findmy_legacy():

    # Get FindMy data from nvram
    cmd = ['/usr/sbin/nvram','-x','-p']
    proc = subprocess.Popen(cmd, shell=False, bufsize=-1,
                            stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (output, unused_error) = proc.communicate()

    findmy_plist = FoundationPlist.readPlistFromString(output)
    findmy_data = {'status':"Disabled"}

    if "fmm-mobileme-token-FMM" in findmy_plist:
        fmm_plist = FoundationPlist.readPlistFromString(findmy_plist["fmm-mobileme-token-FMM"])
        findmy_data['status'] = "Enabled"

        for item in fmm_plist:
            if item == 'username':
                findmy_data['email'] = fmm_plist[item]
            elif item == 'userInfo':
                try:
                    findmy_data['ownerdisplayname'] = fmm_plist[item]['InUseOwnerDisplayName']
                except:
                    continue
            elif item == 'personID':
                findmy_data['personid'] = fmm_plist[item]
            elif item == 'dataclassProperties':
                try:
                    findmy_data['hostname'] = fmm_plist[item]['com.apple.Dataclass.DeviceLocator']['hostname']
                except:
                    continue
            elif item == 'addTime':
                findmy_data['add_time'] = str(int(fmm_plist[item]))

    return findmy_data


def get_findmy():

    # Get FindMy data from on disk files
    if os.path.isfile('/Library/Preferences/com.apple.FindMyMac.plist'):
        info_path = "/Library/Preferences/com.apple.FindMyMac.plist"
    else:
        return {'status':"Disabled"}

    try:
        findmy_plist = FoundationPlist.readPlist(info_path)
    except Exception:
        return {}

    if "FMMEnabled" in findmy_plist and findmy_plist["FMMEnabled"] is True:
        findmy_data = {'status':"Enabled"}

        stat = os.stat(info_path)
        findmy_data['add_time'] = str(int(stat.st_mtime))

        # Get the user account that has an active FindMy
        findmy_data = process_user_prefs(findmy_data)
        if 'email' not in findmy_data:
            findmy_data = process_accounts_dbs(findmy_data)

    else:
        findmy_data = {'status':"Disabled"}

    return findmy_data

def get_user_homes():
    homes = []
    cmd = ['/usr/bin/dscl', '.', '-readall', '/Users', 'NFSHomeDirectory']
    proc = subprocess.Popen(cmd, shell=False, bufsize=-1,
                            stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (output, unused_error) = proc.communicate()

    for user in output.decode("utf-8", errors="ignore").split('\n'):
        if 'NFSHomeDirectory' in user and '/var/empty' not in user:
            home = user.replace("NFSHomeDirectory: ", "").strip()
            if home and ' ' not in home:
                homes.append(home)
    return homes

def _is_person_home(home):
    if not home or not home.startswith('/Users/'):
        return False
    name = os.path.basename(home.rstrip('/'))
    if not name or name in ('Shared', 'Guest') or name.startswith('.'):
        return False
    return os.path.isdir(home)

def get_user_prefs():

    user_prefs = ""

    for home in get_user_homes():
        user_pref = home + '/Library/Preferences/MobileMeAccounts.plist'
        if os.path.isfile(user_pref):
            user_prefs = user_pref + "\n" + user_prefs

    return user_prefs[:-1]

def _mobileme_accounts(pl):
    """Return the Accounts array, or [] when the key is missing (macOS 27 leftover plists)."""
    try:
        accounts = pl.get("Accounts")
    except (KeyError, TypeError, AttributeError):
        accounts = None
    return accounts or []

def process_user_prefs(findmy_data):

    # Get user accounts with active internet accounts
    user_prefs = get_user_prefs()
    if not user_prefs:
        return findmy_data

    for user_pref in user_prefs.split('\n'):
        if not user_pref:
            continue
        try:
            user_data = FoundationPlist.readPlist(user_pref)
            for account in _mobileme_accounts(user_data):
                for service in account.get('Services') or []:
                    # Check if the user is signed into FindMy
                    if service.get("Name") == "FIND_MY_MAC" and service.get("Enabled") == True:
                        if service.get('hostname'):
                            findmy_data['hostname'] = service['hostname']

                        if account.get('AccountID'):
                            findmy_data['email'] = account['AccountID']
                        if account.get('AccountDSID') is not None:
                            findmy_data['personid'] = account['AccountDSID']
                        if account.get('DisplayName'):
                            findmy_data['ownerdisplayname'] = account['DisplayName']
                        else:
                            findmy_data['ownerdisplayname'] = get_owner_display_name(account)
                        return findmy_data
        except Exception:
            continue

    return findmy_data

def get_owner_display_name(account):
    for service in account.get('Services') or []:
        # Prefer MAIL_AND_NOTES / NOTES FullUserName when DisplayName is absent
        if service.get("Name") in ("MAIL_AND_NOTES", "NOTES"):
            if service.get("FullUserName"):
                return service["FullUserName"]
    return ""

def _unarchive_blob(blob):
    if not blob:
        return None
    try:
        from Foundation import NSData, NSKeyedUnarchiver
        data = NSData.dataWithBytes_length_(bytes(blob), len(blob))
        obj = NSKeyedUnarchiver.unarchiveObjectWithData_(data)
        if obj is None:
            return None
        cls = type(obj).__name__
        if 'Boolean' in cls:
            return bool(obj)
        if cls in ('__NSCFNumber', 'NSCFNumber', 'OC_PythonLong', 'OC_PythonInt'):
            try:
                return int(obj.integerValue())
            except Exception:
                pass
        return str(obj)
    except Exception:
        pass
    try:
        pl = plistlib.loads(blob)
        objects = pl.get('$objects') if isinstance(pl, dict) else None
        if not objects:
            return pl
        skip = {
            'NSKeyedArchiver', 'NSMutableString', 'NSString', 'NSNumber',
            'NSMutableDictionary', 'NSDictionary', 'NSDate', 'NSData',
            'NSMutableArray', 'NSArray', 'NSMutableData',
        }
        for obj in objects[1:]:
            if isinstance(obj, (int, float, bool)):
                return obj
            if isinstance(obj, str) and not obj.startswith('$') and obj not in skip:
                return obj
            if isinstance(obj, dict):
                if 'NS.intval' in obj:
                    return int(obj['NS.intval'])
                if 'NS.boolval' in obj:
                    return bool(obj['NS.boolval'])
        return None
    except Exception:
        return None

def _hostname_from_blob(blob):
    if not blob:
        return None
    matches = re.findall(br'[A-Za-z0-9._-]+-fmip\.icloud\.com', blob)
    for raw in matches:
        host = raw.decode('ascii', 'ignore')
        if 'mobile' not in host:
            return host
    return None

def process_accounts_db(home, findmy_data):
    """Fill Find My owner fields from Accounts4.sqlite when MobileMeAccounts.plist is gone."""
    db = os.path.join(home, 'Library/Accounts/Accounts4.sqlite')
    if not os.path.isfile(db):
        db = os.path.join(home, 'Library/Accounts/Accounts3.sqlite')
        if not os.path.isfile(db):
            return None

    tmpdir = tempfile.mkdtemp(prefix='mr-findmy-')
    con = None
    try:
        for ext in ('', '-wal', '-shm'):
            src = db + ext
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(tmpdir, os.path.basename(src)))
        con = sqlite3.connect(os.path.join(tmpdir, os.path.basename(db)))

        locator = con.execute("""
            SELECT ZACTIVE, ZAUTHENTICATED
            FROM ZACCOUNT
            WHERE ZACCOUNTTYPE = (
                SELECT Z_PK FROM ZACCOUNTTYPE
                WHERE ZIDENTIFIER = 'com.apple.account.DeviceLocator'
            )
            ORDER BY ZAUTHENTICATED DESC, ZACTIVE DESC
            LIMIT 1
        """).fetchone()
        if not locator or not (locator[0] or locator[1]):
            return None

        row = con.execute("""
            SELECT Z_PK, ZUSERNAME
            FROM ZACCOUNT
            WHERE ZACCOUNTTYPE = (
                SELECT Z_PK FROM ZACCOUNTTYPE
                WHERE ZIDENTIFIER = 'com.apple.account.AppleAccount'
            )
            ORDER BY ZAUTHENTICATED DESC, ZACTIVE DESC, Z_PK
            LIMIT 1
        """).fetchone()
        if not row:
            return None

        pk, username = row
        if username:
            findmy_data['email'] = username

        for key, blob in con.execute(
                "SELECT ZKEY, ZVALUE FROM ZACCOUNTPROPERTY WHERE ZOWNER=?", (pk,)):
            if key == 'AccountDelegate' and 'hostname' not in findmy_data:
                host = _hostname_from_blob(blob)
                if host:
                    findmy_data['hostname'] = host
                continue
            val = _unarchive_blob(blob)
            if val is None:
                continue
            if key == 'appleId':
                findmy_data['email'] = str(val)
            elif key == 'primaryEmail' and 'email' not in findmy_data:
                findmy_data['email'] = str(val)
            elif key in ('fullName', 'ACPropertyFullName'):
                findmy_data['ownerdisplayname'] = str(val)
            elif key == 'personID':
                findmy_data['personid'] = val

        return findmy_data
    except Exception:
        return None
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)

def process_accounts_dbs(findmy_data):
    for home in get_user_homes():
        if not _is_person_home(home):
            continue
        updated = process_accounts_db(home, findmy_data)
        if updated and updated.get('email'):
            return updated
    return findmy_data

def getDarwinVersion():
    """Returns the Darwin version."""
    # Catalina -> 10.15.7 -> 19.6.0 -> 19
    darwin_version_tuple = platform.release().split('.')
    return int(darwin_version_tuple[0]) 

def main():
    """Main"""

    # Remove old findmymac.sh script, if it exists
    if os.path.isfile(os.path.dirname(os.path.realpath(__file__))+'/findmymac.sh'):
        os.remove(os.path.dirname(os.path.realpath(__file__))+'/findmymac.sh')

    # If greater than macOS 14 (Darwin 23), run new FindMy method
    if getDarwinVersion() > 23:
        result = get_findmy()
    else:
        result = get_findmy_legacy()

    # Write findmy results to cache file
    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
    output_plist = os.path.join(cachedir, 'findmymac.plist')
    FoundationPlist.writePlist(result, output_plist)
#    print FoundationPlist.writePlistToString(result)

if __name__ == "__main__":
    main()
