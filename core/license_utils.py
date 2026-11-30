import json
import base64
import hashlib
import hmac
import wmi
from datetime import date

SECRET_KEY = b'FrameCraftSecretKey2026!'

def xor_crypt(data: bytes, key: bytes) -> bytes:
    return bytes([data[i] ^ key[i % len(key)] for i in range(len(data))])

def generate_license(license_data: dict, save_path: str):
    payload = json.dumps(license_data, ensure_ascii=False).encode()
    encrypted = xor_crypt(payload, SECRET_KEY)
    signature = hmac.new(SECRET_KEY, encrypted, hashlib.sha256).hexdigest()
    with open(save_path, 'wb') as f:
        f.write(base64.b64encode(encrypted) + b'.' + signature.encode())

def load_license(filepath: str) -> dict | None:
    try:
        with open(filepath, 'rb') as f:
            content = f.read()
        enc_b64, sign = content.rsplit(b'.', 1)
        encrypted = base64.b64decode(enc_b64)
        expected_sign = hmac.new(SECRET_KEY, encrypted, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sign.decode(), expected_sign):
            return None
        payload = xor_crypt(encrypted, SECRET_KEY)
        return json.loads(payload)
    except Exception:
        return None

def get_usb_serial() -> str | None:
    """Возвращает идентификатор первого USB-накопителя."""
    try:
        c = wmi.WMI()
        for disk in c.Win32_DiskDrive():
            if "USB" in (disk.InterfaceType or ""):
                return disk.PNPDeviceID.replace("\\", "_")
        return None
    except Exception:
        return None

def get_removable_drives() -> list[dict]:
    """Возвращает список USB-устройств с буквой и серийным номером."""
    result = []
    try:
        c = wmi.WMI()
        for disk in c.Win32_DiskDrive():
            if "USB" not in (disk.InterfaceType or ""):
                continue
            for partition in disk.associators("Win32_DiskDriveToDiskPartition"):
                for logical in partition.associators("Win32_LogicalDiskToPartition"):
                    result.append({
                        "letter": logical.DeviceID.replace(":", ""),
                        "serial": disk.PNPDeviceID.replace("\\", "_")
                    })
    except Exception:
        pass
    return result

def validate_license_data(license_data: dict) -> tuple[bool, list[str]]:
    errors = []
    if not license_data:
        errors.append("Лицензия не загружена")
        return False, errors

    expiry_str = license_data.get('expiry', '')
    try:
        expiry_date = date.fromisoformat(expiry_str)
        if date.today() > expiry_date:
            errors.append(f"Срок действия истёк ({expiry_str})")
    except ValueError:
        errors.append("Некорректная дата")

    # USB проверка: если есть привязка - проверяем, если нет - пропускаем
    required_usb = license_data.get('usb_serial', '')
    if required_usb:
        current_usb = get_usb_serial()
        if not current_usb or current_usb != required_usb:
            errors.append("Требуемый USB-накопитель не подключён")
    # Если USB не указан в лицензии - не требуем его (полная версия без привязки)

    return len(errors) == 0, errors