"""
Fills a new database with realistic sample data: 30 staff, 4 technicians and
about 240 tickets spread over the last 12 weeks.

The dates are worked out from "now", so the sample data always looks current
no matter when you run the app. random.seed(42) makes it the same every time.
"""
import random
from datetime import datetime, timedelta

FMT = "%Y-%m-%d %H:%M:%S"

DEPARTMENTS = {
    "Front Desk": ["Maria Lopez", "James Carter", "Aisha Khan", "Tyler Brooks", "Nina Patel"],
    "Billing": ["Robert Chen", "Emily Davis", "Marcus Reed", "Sofia Rossi"],
    "Dental Assistants": ["Hannah Kim", "Luis Garcia", "Olivia Wright", "Daniel Moore", "Grace Liu", "Ethan Ward"],
    "Hygienists": ["Chloe Martin", "Samuel Price", "Leah Foster", "Victor Nguyen"],
    "Dentists": ["Dr. Amir Haddad", "Dr. Laura Bennett", "Dr. Kevin O'Neil", "Dr. Priya Shah"],
    "Lab": ["Owen Hughes", "Zoe Turner", "Isaac Bell"],
    "Management": ["Diana Walsh", "Peter Novak", "Rachel Adams", "Mark Sullivan"],
}

TECHNICIANS = [  # name, tier
    ("Jordan Ellis", 1),
    ("Priya Raman", 1),
    ("Carlos Mendes", 1),
    ("Alex Whitfield", 2),
]

# name, response target hours, resolve target hours
PRIORITIES = [
    ("Critical", 1, 4),
    ("High", 2, 8),
    ("Medium", 4, 24),
    ("Low", 8, 72),
]

# Each category has a list of (title, description, fix, usual priority) and a weight
# for how often it comes up. Password resets are the most common help desk ticket.
CATEGORIES = {
    "Password and login": (30, [
        ("Locked out of my account", "I typed my password wrong too many times and now it says my account is locked.",
         "Unlocked the account in Active Directory and had the user sign in. Reminded them about the self-service reset page.", "High"),
        ("Password expired", "Windows says my password has expired and I can't remember the old one to change it.",
         "Reset the password, set 'must change at next sign-in' and walked the user through choosing a new one.", "Medium"),
        ("Can't sign in to the patient records system", "The practice management system says my login is invalid since this morning.",
         "Account was disabled after 90 days without a password change. Re-enabled it and reset the password.", "High"),
        ("Need multi-factor authentication set up on new phone", "I got a new phone and the authenticator app codes don't work anymore.",
         "Removed the old MFA device and registered the new phone with the user on a call.", "Medium"),
    ]),
    "Printer": (16, [
        ("Front desk printer jammed", "Paper is stuck in the front desk printer and it won't print check-in forms.",
         "Cleared the paper jam from tray 2 and the rear door. Printed a test page.", "High"),
        ("Printer says offline", "My computer shows the printer as offline but it's turned on.",
         "Printer had picked up a new IP address. Set a DHCP reservation and re-added the printer.", "Medium"),
        ("Need a printer added to my computer", "Please add the billing office printer to my PC.",
         "Added the printer from the print server and set it as the default.", "Low"),
        ("Toner low warning", "The back office printer keeps showing a low toner warning.",
         "Replaced the toner cartridge and ordered two spares.", "Low"),
    ]),
    "Hardware": (14, [
        ("Laptop is very slow", "My laptop takes 10 minutes to start and programs freeze.",
         "Disk was 98% full. Cleared temp files, removed old software and scheduled an SSD upgrade.", "Medium"),
        ("Second monitor not working", "My second monitor says 'no signal'.",
         "Loose DisplayPort cable at the dock. Reseated and secured it.", "Medium"),
        ("Keyboard keys not working", "Several keys on my keyboard stopped working.",
         "Replaced the keyboard from spare stock.", "Low"),
        ("X-ray room PC won't turn on", "The computer in operatory 3 that shows X-rays won't power on.",
         "Failed power supply. Swapped in a spare PC and moved the imaging software license.", "Critical"),
    ]),
    "Software": (14, [
        ("Imaging software crashes", "The X-ray viewing software closes every time I open a patient image.",
         "Updated the imaging software to the latest version and cleared its cache.", "High"),
        ("Need Adobe Acrobat installed", "I need to edit PDF forms for insurance claims.",
         "Assigned an Acrobat license and installed it through the software portal.", "Low"),
        ("Excel won't open attachments", "When I open an Excel file from email it shows Protected View and freezes.",
         "Repaired the Office install and reset the Protected View settings.", "Medium"),
        ("Windows update stuck", "My PC has said 'Working on updates 30%' for an hour.",
         "Restarted the PC, ran the Windows Update troubleshooter and let the update finish.", "Medium"),
    ]),
    "Network and Wi-Fi": (10, [
        ("Wi-Fi keeps dropping in the back office", "The Wi-Fi disconnects every few minutes in the back office.",
         "Access point was on a crowded channel. Changed the channel and lowered transmit power on the neighbor AP.", "High"),
        ("Internet down at the front desk", "No internet on any front desk computer. Can't check patients in.",
         "Network switch under the front desk lost power. Plugged it into the UPS and confirmed all ports up.", "Critical"),
        ("Can't reach the shared drive", "I get 'network path not found' when I open the S: drive.",
         "Mapped drive pointed to the old server name. Updated the mapping through Group Policy.", "Medium"),
    ]),
    "Email": (10, [
        ("Not receiving emails from insurance company", "Emails from the insurance portal stopped coming in.",
         "Messages were going to quarantine. Released them and added the sender domain to the allow list.", "Medium"),
        ("Mailbox full", "Outlook says my mailbox is full and I can't send.",
         "Turned on the online archive and moved mail older than two years into it.", "Medium"),
        ("Suspicious email received", "I got an email asking me to confirm my password. Is it real?",
         "Phishing. Reported it, removed it from all mailboxes and thanked the user for reporting.", "High"),
    ]),
    "New user and access": (6, [
        ("New hire starting Monday", "We have a new dental assistant starting Monday. Please set up their account and PC.",
         "Created the AD account, mailbox and patient records login; set up a PC and added them to the right groups.", "Medium"),
        ("Need access to the billing folder", "I moved to billing and need access to the billing shared folder.",
         "Manager approved. Added the user to the Billing security group.", "Low"),
        ("Remove access for employee who left", "Today is Sam's last day. Please disable their access.",
         "Disabled the account, converted the mailbox to shared and collected the laptop.", "High"),
    ]),
}

# Some categories and people miss the target more often than others, so the
# reports have something real to find:
#  - printer fixes often wait for parts or toner to arrive
#  - new user setups wait on a manager's approval
#  - Carlos is the newest technician and is still learning
MISS_CHANCE = {"Printer": 0.32, "New user and access": 0.28}
SLOW_TECH = "Carlos Mendes"


def resolve_hours(target, category, tech_name):
    """How long a ticket takes to fix: usually well inside the target, sometimes over it."""
    miss = MISS_CHANCE.get(category, 0.08) + (0.22 if tech_name == SLOW_TECH else 0)
    if random.random() < miss:
        return target * random.uniform(1.1, 2.5)
    return target * random.uniform(0.1, 0.9)


def seed(conn, now):
    random.seed(42)
    cur = conn.cursor()

    for dept, names in DEPARTMENTS.items():
        for name in names:
            email = name.replace("Dr. ", "").lower().replace(" ", ".").replace("'", "") + "@riverbenddental.example"
            cur.execute("INSERT INTO requesters (full_name, email, department) VALUES (?, ?, ?)", (name, email, dept))
    for name, tier in TECHNICIANS:
        email = name.lower().replace(" ", ".") + "@riverbenddental.example"
        cur.execute("INSERT INTO technicians (full_name, email, tier) VALUES (?, ?, ?)", (name, email, tier))
    for i, (name, resp, res) in enumerate(PRIORITIES, start=1):
        cur.execute("INSERT INTO priorities (name, sort_order, response_hours, resolve_hours) VALUES (?, ?, ?, ?)",
                    (name, i, resp, res))
    for name in CATEGORIES:
        cur.execute("INSERT INTO categories (name) VALUES (?)", (name,))

    requesters = [r[0] for r in cur.execute("SELECT requester_id FROM requesters")]
    cat_ids = {name: cid for cid, name in cur.execute("SELECT category_id, name FROM categories")}
    pri = {name: (pid, resp, res) for pid, name, resp, res in
           cur.execute("SELECT priority_id, name, response_hours, resolve_hours FROM priorities")}
    techs = cur.execute("SELECT tech_id, full_name, tier FROM technicians").fetchall()
    tier1 = [t for t in techs if t[2] == 1]
    tier2 = [t for t in techs if t[2] == 2]

    cat_names = list(CATEGORIES)
    weights = [CATEGORIES[c][0] for c in cat_names]
    start = now - timedelta(days=84)

    tickets = []
    for n in range(250):
        if n < 5:
            # A few brand-new tickets from the last few hours that nobody has picked up yet.
            created = now - timedelta(minutes=random.randint(10, 240))
        else:
            # Tickets come in during work hours (8 AM to 5 PM), Monday to Friday.
            # Mondays are busiest: everything that broke over the weekend gets reported.
            while True:
                day = start + timedelta(days=random.randint(0, 84))
                busy = {0: 1.0, 1: 0.75, 2: 0.65, 3: 0.65, 4: 0.55}.get(day.weekday(), 0)
                if random.random() < busy:
                    break
            created = day.replace(hour=random.randint(8, 16), minute=random.randint(0, 59), second=0, microsecond=0)
            if created >= now:
                continue
        cat = random.choices(cat_names, weights)[0]
        title, desc, fix, usual = random.choice(CATEGORIES[cat][1])
        # Sometimes the user picks a different priority than usual.
        pname = usual if random.random() < 0.8 else random.choice(list(pri))
        pid, resp_target, res_target = pri[pname]
        requester = random.choice(requesters)
        tech = random.choice(tier2) if pname == "Critical" or random.random() < 0.15 else random.choice(tier1)

        age_h = (now - created).total_seconds() / 3600
        res_h = resolve_hours(res_target, cat, tech[1])
        resp_h = min(res_h * 0.5, resp_target * random.uniform(0.1, 1.3))
        # A ticket is still open if it isn't due to be fixed yet. Tickets from the last
        # working days are often still being worked on, and a few from the last 3 weeks got
        # forgotten (these show up as overdue).
        stays_open = (res_h > age_h or (age_h < 120 and random.random() < 0.4)
                      or (age_h < 21 * 24 and random.random() < 0.04))

        if stays_open:
            if n < 5:  # nobody has looked at it yet
                status, tech_id, first_resp = "New", None, None
            else:
                status = random.choice(["In progress", "In progress", "Waiting on user"])
                tech_id, first_resp = tech[0], min(created + timedelta(hours=resp_h), now)
            resolved_at = resolution = None
        else:
            status, tech_id = "Resolved", tech[0]
            first_resp = created + timedelta(hours=resp_h)
            resolved_at = created + timedelta(hours=res_h)
            resolution = fix

        ticket = (title, desc, requester, cat_ids[cat], pid, tech_id, status, created.strftime(FMT),
                  first_resp and first_resp.strftime(FMT), resolved_at and resolved_at.strftime(FMT), resolution)
        updates = [("System", "Ticket submitted.", created)]
        if first_resp:
            updates.append((tech[1], f"Assigned to {tech[1]}. Status changed to In progress.", first_resp))
        if status == "Waiting on user":
            updates.append((tech[1], "Emailed the user for more details. Status changed to Waiting on user.",
                            first_resp + timedelta(minutes=20)))
        if resolved_at:
            updates.append((tech[1], f"Resolved: {fix}", resolved_at))
        tickets.append((created, ticket, updates))

    # Save oldest first, so ticket numbers go up over time like in a real system.
    tickets.sort(key=lambda x: x[0])
    for _, ticket, updates in tickets:
        cur.execute(
            """INSERT INTO tickets (title, description, requester_id, category_id, priority_id, tech_id, status,
                                    created_at, first_response_at, resolved_at, resolution)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", ticket)
        tid = cur.lastrowid
        for author, note, when in updates:
            cur.execute("INSERT INTO ticket_updates (ticket_id, author, note, created_at) VALUES (?, ?, ?, ?)",
                        (tid, author, note, when.strftime(FMT)))

    conn.commit()
