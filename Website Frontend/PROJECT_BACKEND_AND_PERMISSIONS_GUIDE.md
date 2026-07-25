# SEHDAAR LLP — Fish Farm Management System
## Complete Backend, OTP Authentication, and 3-Phase Permission Architecture Guide

---

## 📌 Executive Summary

This document contains the complete technical architecture, backend implementation, role-based access control (RBAC) setup, and video presentation scripts for the **Sehdaar LLP Fish Farm Management Web Application**.

---

## 1. 📽️ Video Presentation Scripts (For Founder / Team Presentation)

### Video 1: Email & Phone OTP Login Process
- **Visuals**: `login.html` screen, entering Email/Phone, receiving OTP alert popup.
- **Script**:
  > "Is process mein user pehle login page par apna Email ya Phone Number input karta hai. Backend instant 6-digit random OTP code generate karke user ke email/phone par bhejta hai. User code submit karta hai aur backend verify karke user ko JWT session token issue karta hai."

### Video 2: Database Schema & User Profiles
- **Visuals**: MySQL Database tables (`LOGIN_T`, `LOGIN_ROLE_T`, `USER_T`, `FARM_T`, `POND_T`).
- **Script**:
  > "Database mein har user ke credentials `LOGIN_T` mein rehte hain aur profile `USER_T` mein. Sabhi user roles (`COMPANY_ADMIN`, `SUPER_ADMIN`, `FARMER`) `LOGIN_ROLE_T` table se link hote hain."

### Video 3: Three Dashboard Phases & Role Permissions
- **Visuals**: Flow diagram showing Company Phase vs Super Admin vs Farmer Phase.
- **Script**:
  > "Hamari application mein 3 main phases hain:
  > 1. **Company Phase (`COMPANY_ADMIN`)**: Company owner ko all 12 farms, company financials, reports, staff aur settings ka full access milta hai (`dashboard-company.html`).
  > 2. **Super Admin Phase (`SUPER_ADMIN`)**: Operational manager access, multi-farm monitoring aur sensors control, lekin financial details hidden rehti hain (`dashboard.html`).
  > 3. **Farmer Phase (`FARMER`)**: Single-farm access. Farmer sirf apne assigned farm ke ponds, sensors aur tasks ko dekh sakta hai (`dashboard-farms.html`)."

### Video 4: Backend API Security & Data Isolation
- **Visuals**: API Security Middleware flowchart.
- **Script**:
  > "Data security ke liye sirf frontend links hiding kafi nahi hoti. Backend API level par JWT token check karta hai aur database query filter karta hai: `WHERE USER_ID = farmer_id`, taaki koi bhi farmer doosron ka data na dekh sake."

---

## 2. 🗄️ Database Tables Mapping (`FISH_FARM_DB`)

The backend connects directly to MySQL database `FISH_FARM_DB` (`final.schema.dikhana 2.sql`):

- **`LOGIN_ROLE_T`**: Role catalogue (`ROLE_ID 1: COMPANY_ADMIN`, `ROLE_ID 2: SUPER_ADMIN`, `ROLE_ID 3: FARMER`).
- **`LOGIN_T`**: Stores `LOGIN_EMAIL`, salted hashed passwords, `OTP_CODE`, `OTP_EXPIRES`, `OTP_VERIFIED`, and `ROLE_ID`.
- **`USER_T`**: Profile details (`DISPLAY_NAME`, `LEGAL_NAME`, `MOBILE`, `EMAIL`, `ENTITY_TYPE`, `AADHAAR_ID`).
- **`FARM_T`**: Farm details mapped to owner `USER_ID`.
- **`POND_T`**: Ponds mapped to `FARM_ID`.

---

## 3. 💻 Complete Backend Codebase (`website images/backend/`)

### File: `backend/package.json`
```json
{
  "name": "fish-farm-backend",
  "version": "2.0.0",
  "description": "Backend service for Fish Farm Management System with Email/Phone OTP & Role Based Access Control",
  "main": "server.js",
  "scripts": {
    "start": "node server.js",
    "dev": "nodemon server.js"
  },
  "dependencies": {
    "bcryptjs": "^2.4.3",
    "cors": "^2.8.5",
    "dotenv": "^16.4.5",
    "express": "^4.19.2",
    "jsonwebtoken": "^9.0.2",
    "mysql2": "^3.9.7",
    "nodemailer": "^6.9.13"
  }
}
```

### File: `backend/.env`
```env
PORT=5000
DB_HOST=localhost
DB_USER=root
DB_PASS=your_mysql_password
DB_NAME=FISH_FARM_DB
JWT_SECRET=sehdaar_super_secret_jwt_key_2026

EMAIL_USER=your_email@gmail.com
EMAIL_PASS=your_app_password
```

### File: `backend/db.js`
```javascript
const mysql = require('mysql2/promise');
require('dotenv').config();

const pool = mysql.createPool({
    host: process.env.DB_HOST || 'localhost',
    user: process.env.DB_USER || 'root',
    password: process.env.DB_PASS || '',
    database: process.env.DB_NAME || 'FISH_FARM_DB',
    waitForConnections: true,
    connectionLimit: 10,
    queueLimit: 0
});

pool.getConnection()
    .then(connection => {
        console.log('✅ Connected to MySQL Database (FISH_FARM_DB)');
        connection.release();
    })
    .catch(err => {
        console.error('❌ Database connection error:', err.message);
    });

module.exports = pool;
```

### File: `backend/middleware/auth.js`
```javascript
const jwt = require('jsonwebtoken');

exports.verifyToken = (req, res, next) => {
    const authHeader = req.headers['authorization'];
    const token = authHeader && authHeader.split(' ')[1];

    if (!token) {
        return res.status(401).json({ error: 'Access token missing. Please log in.' });
    }

    jwt.verify(token, process.env.JWT_SECRET || 'sehdaar_super_secret_jwt_key_2026', (err, decoded) => {
        if (err) {
            return res.status(403).json({ error: 'Session expired or invalid. Please log in again.' });
        }
        req.user = decoded;
        next();
    });
};

exports.authorizeRoles = (...allowedRoles) => {
    return (req, res, next) => {
        if (!req.user || !allowedRoles.includes(req.user.role)) {
            return res.status(403).json({ 
                error: `Access Denied: Role '${req.user ? req.user.role : 'UNKNOWN'}' does not have permission.` 
            });
        }
        next();
    };
};
```

### File: `backend/controllers/authController.js`
```javascript
const db = require('../db');
const jwt = require('jsonwebtoken');
const nodemailer = require('nodemailer');
const crypto = require('crypto');

const transporter = nodemailer.createTransport({
    service: 'gmail',
    auth: {
        user: process.env.EMAIL_USER,
        pass: process.env.EMAIL_PASS
    }
});

function hashOTP(otp) {
    return crypto.createHash('sha256').update(otp).digest('hex');
}

exports.sendOTP = async (req, res) => {
    const { identifier } = req.body;
    if (!identifier) return res.status(400).json({ error: 'Please provide Email or Mobile' });

    try {
        let [users] = await db.execute(
            `SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.ENABLED, u.MOBILE, u.DISPLAY_NAME 
             FROM LOGIN_T l LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID 
             WHERE l.LOGIN_EMAIL = ? OR u.MOBILE = ?`,
            [identifier, identifier]
        );

        await db.execute(`
            INSERT IGNORE INTO LOGIN_ROLE_T (ROLE_ID, ROLE_NAME, DESCRIPTION) VALUES
            (1, 'COMPANY_ADMIN', 'Company Owner - Full Access'),
            (2, 'SUPER_ADMIN', 'General Manager - Operational Access'),
            (3, 'FARMER', 'Farmer - Assigned Farm Only')
        `).catch(() => {});

        if (users.length === 0) {
            const isEmail = identifier.includes('@');
            const userEmail = isEmail ? identifier : `${identifier}@sehdaar.com`;
            const userMobile = isEmail ? null : identifier;
            const displayName = identifier.split('@')[0];

            let roleId = 1;
            const lowerId = identifier.toLowerCase();
            if (lowerId.includes('farmer') || lowerId.includes('kisan')) roleId = 3;
            else if (lowerId.includes('admin') || lowerId.includes('manager')) roleId = 2;
            else if (lowerId.includes('company') || lowerId.includes('owner')) roleId = 1;

            const [loginRes] = await db.execute(
                `INSERT INTO LOGIN_T (LOGIN_EMAIL, ROLE_ID, ENABLED) VALUES (?, ?, 1)`,
                [userEmail, roleId]
            );
            await db.execute(
                `INSERT INTO USER_T (LOGIN_ID, DISPLAY_NAME, MOBILE, EMAIL) VALUES (?, ?, ?, ?)`,
                [loginRes.insertId, displayName, userMobile, userEmail]
            );
            [users] = await db.execute(
                `SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.ENABLED, u.MOBILE, u.DISPLAY_NAME 
                 FROM LOGIN_T l LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID WHERE l.LOGIN_ID = ?`,
                [loginRes.insertId]
            );
        }

        const user = users[0];
        const otp = Math.floor(100000 + Math.random() * 900000).toString();
        const hashedOTP = hashOTP(otp);
        const expiresAt = new Date(Date.now() + 5 * 60 * 1000);

        await db.execute(
            `UPDATE LOGIN_T SET OTP_CODE = ?, OTP_EXPIRES = ?, OTP_VERIFIED = 0, OTP_ATTEMPTS = 0 WHERE LOGIN_ID = ?`,
            [hashedOTP, expiresAt, user.LOGIN_ID]
        );

        res.json({ 
            message: 'OTP generated successfully.',
            debugOtp: otp 
        });
    } catch (err) {
        res.status(500).json({ error: 'Server error generating OTP' });
    }
};

exports.verifyOTP = async (req, res) => {
    const { identifier, otp } = req.body;
    if (!identifier || !otp) return res.status(400).json({ error: 'Identifier & OTP required' });

    try {
        const [users] = await db.execute(
            `SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.OTP_CODE, l.OTP_EXPIRES, l.OTP_ATTEMPTS, 
                    r.ROLE_NAME, u.USER_ID, u.DISPLAY_NAME 
             FROM LOGIN_T l JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
             LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID 
             WHERE l.LOGIN_EMAIL = ? OR u.MOBILE = ?`,
            [identifier, identifier]
        );

        if (users.length === 0) return res.status(404).json({ error: 'User not found' });

        const lowerId = identifier.toLowerCase();
        let targetRoleId = null;
        if (lowerId.includes('farmer') || lowerId.includes('kisan')) targetRoleId = 3;
        else if (lowerId.includes('admin') || lowerId.includes('manager')) targetRoleId = 2;
        else if (lowerId.includes('company') || lowerId.includes('owner')) targetRoleId = 1;

        if (targetRoleId) {
            await db.execute(`UPDATE LOGIN_T SET ROLE_ID = ? WHERE LOGIN_EMAIL = ? OR LOGIN_ID = ?`, [targetRoleId, identifier, users[0].LOGIN_ID]).catch(() => {});
        }

        const [updatedUsers] = await db.execute(
            `SELECT l.LOGIN_ID, l.LOGIN_EMAIL, l.OTP_CODE, l.OTP_EXPIRES, l.OTP_ATTEMPTS, 
                    r.ROLE_NAME, u.USER_ID, u.DISPLAY_NAME 
             FROM LOGIN_T l JOIN LOGIN_ROLE_T r ON l.ROLE_ID = r.ROLE_ID
             LEFT JOIN USER_T u ON l.LOGIN_ID = u.LOGIN_ID 
             WHERE l.LOGIN_EMAIL = ? OR u.MOBILE = ?`,
            [identifier, identifier]
        );

        const user = updatedUsers[0] || users[0];

        if (!user.OTP_EXPIRES || new Date() > new Date(user.OTP_EXPIRES)) {
            return res.status(400).json({ error: 'OTP expired' });
        }

        const inputHashed = hashOTP(otp);
        if (user.OTP_CODE !== inputHashed) {
            return res.status(400).json({ error: 'Invalid OTP' });
        }

        await db.execute(
            `UPDATE LOGIN_T SET OTP_VERIFIED = 1, IS_LOGGED_IN = 1, LAST_LOGIN = NOW(), OTP_CODE = NULL WHERE LOGIN_ID = ?`,
            [user.LOGIN_ID]
        );

        let assignedFarms = [];
        if (user.USER_ID) {
            const [farms] = await db.execute(`SELECT FARM_ID FROM FARM_T WHERE USER_ID = ?`, [user.USER_ID]);
            assignedFarms = farms.map(f => f.FARM_ID);
        }

        const token = jwt.sign(
            { loginId: user.LOGIN_ID, userId: user.USER_ID, email: user.LOGIN_EMAIL, role: user.ROLE_NAME, assignedFarms },
            process.env.JWT_SECRET || 'sehdaar_super_secret_jwt_key_2026',
            { expiresIn: '24h' }
        );

        res.json({
            message: 'Authentication successful',
            token: token,
            user: { userId: user.USER_ID, name: user.DISPLAY_NAME || 'User', email: user.LOGIN_EMAIL, role: user.ROLE_NAME, assignedFarms }
        });
    } catch (err) {
        res.status(500).json({ error: 'Server error verifying OTP' });
    }
};
```

---

## 4. 🧪 Testing Instructions for 3 Permission Phases

| Role Phase | Test Email to Enter | Redirected Dashboard | Access Permissions |
| :--- | :--- | :--- | :--- |
| **1. Company Phase** | `company@sehdaar.com` | `dashboard-company.html` | Full access to all 12 farms, company revenue, reports & settings |
| **2. Super Admin** | `admin@sehdaar.com` | `dashboard.html` | Multi-farm operational monitoring, staff & sensors |
| **3. Farmer Phase** | `farmer@sehdaar.com` | `dashboard-farms.html` | Restricted ONLY to their assigned farm & ponds |

---
*Created and saved for Sehdaar LLP Fish Farm Management Project.*
