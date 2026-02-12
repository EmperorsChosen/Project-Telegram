from lxml import etree
import re

def build_lot_response(data, okpo):
    text = data.get('text', '')
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    resp = etree.Element("REQ") # [cite: 55, 83]
    etree.SubElement(resp, "OKPO").text = str(okpo) # [cite: 39, 57]
    etree.SubElement(resp, "photo").text = "T" if data.get('has_photo') else "F" # [cite: 40, 58]

    # Змінні для збору даних
    email = ""
    phone_general = ""
    extra_phones = []
    relationships = []
    addresses = []

    # Покроковий розбір рядків
    current_section = ""
    for line in lines:
        # Шукаємо Email (просто за символом @) [cite: 42, 59]
        if "@" in line and not email:
            email_match = re.search(r'[\w\.-]+@[\w\.-]+', line)
            if email_match: email = email_match.group(0)

        # Визначаємо секцію
        if "Основний" in line:
            current_section = "main_phone"
            continue
        elif "Додаткові" in line:
            current_section = "extra_phones"
            continue
        elif "Пов`язані особи" in line:
            current_section = "rels"
            continue
        elif "Адреси" in line:
            current_section = "addr"
            continue

        # Збираємо дані
        if current_section == "main_phone" and ")" in line:
            # Очищаємо рядок від усього, крім цифр
            phone = "".join(filter(str.isdigit, line))
            if phone:
                phone_general = phone
            current_section = "" # Після основного телефону секція закривається
            
        elif current_section == "extra_phones" and ")" in line:
            if "відсутні" not in line.lower():
                phone = "".join(filter(str.isdigit, line))
                if phone: extra_phones.append(phone)
        elif current_section == "rels" and ")" in line:
            # Формат: 1)ПІБ, /ІПН, Тип; [cite: 49, 68, 69, 70]
            parts = line.split(',')
            if len(parts) >= 3:
                name = re.sub(r'^\d+\)', '', parts[0]).strip()
                ipn = "".join(filter(str.isdigit, parts[1]))
                rel_type = parts[2].replace(';', '').strip()
                relationships.append({"name": name, "ipn": ipn, "type": rel_type})
        elif current_section == "addr" and ")" in line:
            addr = re.sub(r'^\d+\)', '', line).replace(';', '').strip()
            addresses.append(addr) # [cite: 50, 78]

    # Наповнюємо XML отриманими даними
    etree.SubElement(resp, "email").text = email
    etree.SubElement(resp, "phone_general").text = phone_general
    
    # Додаткові телефони (до 10) [cite: 47, 61-66]
    for i in range(1, 11):
        val = extra_phones[i-1] if i <= len(extra_phones) else ""
        etree.SubElement(resp, f"phone_{i}").text = val

    # Пов'язані особи (до 10) [cite: 48, 67-77]
    for rel in relationships[:10]:
        rel_node = etree.SubElement(resp, "realationship")
        etree.SubElement(rel_node, "name").text = rel['name']
        etree.SubElement(rel_node, "ipn").text = rel['ipn']
        etree.SubElement(rel_node, "type").text = rel['type']

    # Адреси (до 3) [cite: 50, 78-80]
    for i in range(1, 4):
        val = addresses[i-1] if i <= len(addresses) else ""
        etree.SubElement(resp, f"adress_{i}").text = val

    # Суди та майбутні суди [cite: 51-54, 81-82]
    etree.SubElement(resp, "court").text = "T" if "/court_" in text else "F"
    etree.SubElement(resp, "future_court").text = "T" if "/courtdo_" in text else "F"
    
    return etree.tostring(resp, encoding='utf-8', xml_declaration=True, pretty_print=True).decode()