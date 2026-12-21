<div align="center">

# 🔍 FindIt AI

### Lost Something? Let AI Find It.

**AI-Based Lost and Found Item Matching System**

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)

A web application that helps people report lost and found belongings and discover likely matches.

[Features](#-key-features) • [How It Works](#-how-it-works) • [Matching](#-matching-methodology) • [Setup](#-installation-and-setup-windows) • [Team](#-project-team)

</div>

---

## 📖 Project Overview

When something goes missing on a campus or in a public place, the search usually depends on notice boards, group messages and word of mouth. The owner and the finder may never see each other's posts.

**FindIt AI** brings both sides to one place. Users report what they lost or found, and the application compares reports using **text, photos, location names and dates**. Each result has a score and plain-language reasons. When a saved match links two different users, both receive a notification with the other person's contact details.

The matching uses explainable, rule-based similarity techniques that run locally. It does not use a trained deep learning model or an external AI service.

## ✨ Key Features

| Feature | What it does |
|---|---|
| 🔐 **User accounts** | Registration and login, with passwords stored as salted PBKDF2-SHA256 hashes |
| 📝 **Lost and found reporting** | Item details, category, location, date, contact details and an optional photo |
| 🔤 **Text matching** | Compares names, descriptions, categories, colours, brands and model numbers |
| 🖼️ **Image matching** | Basic comparison of photo colours and layout |
| 📍 **Location matching** | Compares the place names entered in the reports |
| 📊 **Match scores** | Percentage, confidence label, score breakdown, reasons and cautions |
| 🔎 **Search filters** | Narrow candidates by item name, category and location |
| 🔔 **Match notifications** | Both users see the matched item and each other's name, email and phone number |
| 🗂️ **My Items** | View, search, filter, edit and delete your reports, and update their status |
| 📈 **Dashboard** | Summary of your reports, matches and recent activity |

## 📸 Application Screenshots

Screenshots will be added soon.

<!--
GALLERY TEMPLATE (hidden until screenshots exist)
1. Create a folder named screenshots/ next to README.md.
2. Save your images there using the names below, or change the paths to match.
3. Delete the line "Screenshots will be added soon." and the comment markers around this block.

<table>
  <tr>
    <td align="center" width="50%"><img src="screenshots/home.png" alt="Home page"><br><b>Home</b><br>Introduction and report buttons</td>
    <td align="center" width="50%"><img src="screenshots/login.png" alt="Login page"><br><b>Login / Register</b><br>Secure access to your account</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/dashboard.png" alt="Dashboard"><br><b>Dashboard</b><br>Your reports and matches at a glance</td>
    <td align="center"><img src="screenshots/report-lost.png" alt="Report Lost Item page"><br><b>Report Lost Item</b><br>Describe what you lost</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/report-found.png" alt="Report Found Item page"><br><b>Report Found Item</b><br>Describe what you found</td>
    <td align="center"><img src="screenshots/find-matches.png" alt="Find Matches page"><br><b>Find Matches</b><br>Scores with reasons</td>
  </tr>
</table>
-->

## 🔄 How It Works

1. **Register or log in.**
2. **Report an item** as lost or found, with a description, location, date and optional photo.
3. **Open Find Matches**, choose one of your open reports and start the search.
4. **Review the results.** Your report is compared with open reports of the opposite type from other users.
5. **Check notifications.** A score of 60% or higher is saved as a match, and both users are notified.
6. **Verify and return.** Contact each other, confirm ownership, then update your report's status in My Items.

```mermaid
flowchart TD
    A[Register or log in] --> B[Report a lost or found item]
    B --> C[Run Find Matches]
    C --> D[Compare text, photos, location and date]
    D --> E{Score 60% or higher?}
    E -- Yes --> F[Save match and notify both users]
    E -- No --> G[Show only as a low match]
    F --> H[Verify ownership and return item]
    H --> I[Update status in My Items]
```

## 🧠 Matching Methodology

### Text similarity

| Part | Weight | Method |
|---|---|---|
| Item name | 30% | Shared words and similar spelling |
| Description | 35% | TF-IDF cosine similarity and weighted keyword overlap (uses name and description) |
| Category | 15% | Same category scores full; "Others" is neutral |
| Attributes | 20% | Colours, brands and model numbers |

If there are no comparable attributes, the other weights are rescaled.

### Image similarity

Using Pillow and NumPy, the central part of each photo is compared by:

- **Colour (70%):** a 64-bin RGB histogram
- **Layout (30%):** a 64-bit difference hash

This raw value is rescaled so that 0.5 or lower scores zero. The method does not recognise objects, so treat it as a supporting clue.

### Location similarity

The report forms collect place names, which are compared word by word. For example, "Library" and "Central Library" score 80%. The code can also calculate Haversine distance when both reports have coordinates, but the current forms do not collect them.

### Final score

| Signal | Weight |
|---|---|
| Text | 50% |
| Image | 30% |
| Location | 20% |

```text
Final score = 0.5 × Text + 0.3 × Image + 0.2 × Location
```

If photos cannot be compared, the image weight is removed and the others are rescaled (about 71% text and 29% location).

Two safety rules limit misleading results:

- If the text score is below 30%, the final score cannot exceed the text score plus 20 points.
- If the found date is more than one day before the lost date, the final score is capped at 45%.

Dates add reasons and cautions but carry no weight in the average.

| Score | Label |
|---|---|
| 90–100% | Very High Match |
| 75–89% | High Match |
| 50–74% | Possible Match |
| Below 50% | Low Match |

A match is saved and notified only at **60% or higher**. A high score means "worth checking", not proof of ownership.

## 🛠️ Technology Stack

| Technology | Used for |
|---|---|
| **Python** | Application and matching logic |
| **Streamlit** | Web interface |
| **SQLite** | Local database |
| **SQLAlchemy** | Database models and queries |
| **Pillow** | Image validation and processing |
| **NumPy** | Image similarity calculations |
| **HTML and CSS** | Custom interface styling |

## 🏗️ Project Architecture

```text
FindIt-AI/
├── app.py                  # Entry point, home page and navigation
├── config.py               # Settings, weights and threshold
├── database.py             # Tables, accounts, items, matches, notifications
├── requirements.txt        # Python dependencies
├── assets/                 # logo.png and style.css
├── data/                   # findit_ai.db (SQLite)
├── models/
│   ├── ai_models.py        # Helper functions around the matching modules
│   └── database_models.py  # Database model helpers
├── modules/
│   ├── text_matching.py
│   ├── image_matching.py
│   ├── location_matching.py
│   ├── match_engine.py     # Combines the signals
│   └── notifications.py    # Match alerts and contact details
├── pages/
│   ├── login.py
│   ├── dashboard.py
│   ├── report_lost_item.py
│   ├── report_found_item.py
│   ├── find_matches.py
│   └── my_items.py
├── uploads/
│   ├── lost_items/
│   └── found_items/
└── utils/
    ├── helpers.py          # Image saving and reference IDs
    ├── ui.py               # Shared interface components
    └── validators.py       # Form validation
```

The database has four tables: `users`, `items`, `matches` and `notifications`.

## 💻 Installation and Setup (Windows)

**You need** [Python](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads). Select "Add Python to PATH" while installing Python.

Open **Command Prompt** and run:

```bat
git clone https://github.com/chandana030308/FindIt-AI.git
cd FindIt-AI
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser, usually at `http://localhost:8501`. Press `Ctrl + C` to stop it.

> The first installation can take a while because `requirements.txt` includes large packages.

**Using PowerShell?** Activate with `.venv\Scripts\Activate.ps1`. If scripts are blocked, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

## 🚀 Future Enhancements

These are ideas and are **not yet implemented**:

- Deep learning models for meaning-based text and object-based image matching
- Map-based location selection to enable distance matching
- Automatic matching as soon as a report is submitted
- Email or SMS alerts
- User consent before contact details are shared
- A mobile application

## 👩‍💻 Project Team

1. **K. Chandana**
2. **K. Rama Chandrika**
3. **G Harshitha**

**Institution:** Malla Reddy Engineering College for Women (MRECW)

## 🎯 Conclusion

FindIt AI turns scattered lost and found messages into structured reports that can be compared. By combining text, photo and location clues with clear explanations, it helps people find likely matches and get in touch, while leaving the final ownership check to them.
