# Personal Expense Tracker – Mobile Application

A Flutter-based, offline-first personal expense tracking application designed to manage daily finances, track transactions, monitor cash and account balances, and synchronize financial data with the Windows Desktop Expense Tracker.

The application uses a local SQLite database, allowing users to manage their expenses without requiring an internet connection.

## Features

### 1. Dashboard
- Overview of financial activities.
- Quick access to transaction information.
- Summary of account and cash balances.

### 2. Transaction Management
- Add and manage financial transactions.
- View transaction history.
- Organize and track transactions using categories.

### 3. Cash Management
- Dedicated cash wallet management.
- Track cash balances and related transactions.

### 4. Local Database Management
- SQLite-based local database.
- Offline-first architecture.
- Persistent storage of financial information.
- Independent database on each device.

### 5. Data Synchronization
Supports manual data exchange with the Windows Desktop Expense Tracker through compatible export and import formats.

**Full Database Synchronization (.db)**

- Export the complete SQLite database from mobile.
- Import or restore a desktop database into mobile.
- Preserve account information, cash balances, initial balances, categories, settings, and transactions.
- Flush SQLite WAL changes before exporting a standalone database file.

**Incremental Synchronization (.csv)**

- Export transaction history as CSV.
- Import CSV ledgers.
- Automatically skip duplicate transaction rows during CSV import.
- Exchange transaction data between desktop and mobile.

**Important:** Restoring a complete `.db` file replaces the receiving device's existing database. Use database restoration when transferring a complete snapshot rather than independently maintaining changes on both devices.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | Flutter |
| Programming Language | Dart |
| Database | SQLite |
| Database Access | Dart SQLite packages |
| Data Exchange | CSV, SQLite Database |
| UI | Material Design |
| Platforms | Android, iOS |

## Project Structure

```text
mobile_app/
│
├── android/               # Android platform configuration
├── ios/                   # iOS platform configuration
├── assets/                # Application assets
│
├── lib/
│   ├── config/            # Application configuration
│   ├── data/              # Database helper
│   ├── models/            # Data models
│   ├── screens/           # Application screens
│   ├── services/          # Business logic and sync services
│   ├── theme/             # Application theme
│   ├── utils/             # Utility functions
│   ├── widgets/           # Reusable UI components
│   └── main.dart          # Application entry point
│
├── test/                  # Application tests
│
├── pubspec.yaml           # Dependencies and configuration
├── pubspec.lock           # Dependency lock file
└── README.md
```

## Getting Started

### Prerequisites

- Flutter SDK
- Dart SDK (included with Flutter)
- Android Studio or Visual Studio Code
- Android Emulator or a physical Android device

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/psh-17/Expense-Tracker.git
```

**2. Switch to the mobile application branch**

```bash
git switch mobile-app
```

**3. Navigate to the Flutter project**

```bash
cd mobile_app
```

**4. Install dependencies**

```bash
flutter pub get
```

**5. Run the application**

```bash
flutter run
```

## Running Tests

Execute the Flutter test suite:

```bash
flutter test
```

## Building the Application

To generate a release APK:

```bash
flutter build apk --release
```

The generated APK can be found at:

```text
build/app/outputs/flutter-apk/app-release.apk
```

## Desktop Application Compatibility

This mobile application is designed to work alongside the Windows Desktop Expense Tracker.

Both applications:
- Operate independently.
- Maintain their own local SQLite databases.
- Follow a compatible database schema.
- Support manual data exchange through backup and import/export functionality.

There is currently no automatic network-based synchronization between the applications.

## Repository

**GitHub:** https://github.com/psh-17/Expense-Tracker

**Branch:** `mobile-app`

## License

This project is maintained as a personal expense management application.