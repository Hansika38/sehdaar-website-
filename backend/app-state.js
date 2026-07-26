/**
 * SEHDAAR LLP - Central Application State Management Layer
 * 
 * This file serves as the unified Data Layer for the entire dashboard application.
 * All pages load data from here and modify data through these simulated API helper calls.
 * 
 * SCALABILITY BENEFIT:
 * When migrating to a real backend database (Node.js, Python/Django, Firebase, PHP, etc.),
 * developers only need to rewrite these functions to make async HTTP fetch() API calls. 
 * The UI components (.html files) will NOT require any logic refactoring.
 */

const AppState = (() => {
  // --- DEFAULT DATA INITIALIZATION ---
  const DEFAULTS = {
    farms: [
      { id: "F001", name: "Punjab Aqua Farm", location: "Ludhiana", size: 12.5, manager: "Rajesh Kumar", status: "Active" },
      { id: "F002", name: "Sehdaar Breeding Ground", location: "Amritsar", size: 8.2, manager: "Suresh Singh", status: "Active" },
      { id: "F003", name: "Malwa Fish Farm", location: "Bathinda", size: 15.0, manager: "Harpreet Singh", status: "Active" }
    ],
    ponds: [
      { id: "P001", name: "Pond A - Nursery", farm: "Punjab Aqua Farm", area: 2.5, depth: 1.8, species: "Rohu", status: "Active" },
      { id: "P002", name: "Pond B - Growout", farm: "Punjab Aqua Farm", area: 3.0, depth: 2.0, species: "Catla", status: "Active" },
      { id: "P003", name: "Pond C - Stocking", farm: "Sehdaar Breeding Ground", area: 1.8, depth: 1.5, species: "Mrigal", status: "Active" },
      { id: "P004", name: "Pond D - Breeding", farm: "Sehdaar Breeding Ground", area: 2.0, depth: 1.8, species: "Grass Carp", status: "Active" },
      { id: "P005", name: "Pond E - Growout 2", farm: "Malwa Fish Farm", area: 4.5, depth: 2.2, species: "Common Carp", status: "Active" }
    ],
    species: [
      { id: "S001", name: "Rohu", scientific: "Labeo rohita", growthHalf: 180, growthOne: 360, growthMarket: 540, tempRange: "22-32°C", phRange: "7.0-8.5", minDO: 4.0, status: "Active" },
      { id: "S002", name: "Catla", scientific: "Catla catla", growthHalf: 150, growthOne: 300, growthMarket: 480, tempRange: "24-34°C", phRange: "7.2-8.5", minDO: 4.5, status: "Active" },
      { id: "S003", name: "Mrigal", scientific: "Cirrhinus cirrhosus", growthHalf: 200, growthOne: 380, growthMarket: 600, tempRange: "20-32°C", phRange: "6.8-8.2", minDO: 3.5, status: "Active" },
      { id: "S004", name: "Grass Carp", scientific: "Ctenopharyngodon idella", growthHalf: 160, growthOne: 320, growthMarket: 450, tempRange: "18-30°C", phRange: "7.0-8.2", minDO: 3.8, status: "Active" },
      { id: "S005", name: "Common Carp", scientific: "Cyprinus carpio", growthHalf: 140, growthOne: 280, growthMarket: 420, tempRange: "15-32°C", phRange: "6.5-8.5", minDO: 3.0, status: "Active" }
    ],
    fish: [
      { id: "B001", tag: "RFID-RH-01", species: "Rohu", pond: "Pond A - Nursery", gender: "Mixed", date: "2026-03-10", supplier: "Gurdaspur Hatchery", status: "Healthy" },
      { id: "B002", tag: "RFID-CT-02", species: "Catla", pond: "Pond B - Growout", gender: "Mixed", date: "2026-03-15", supplier: "Nabha Fish Farms", status: "Healthy" },
      { id: "B003", tag: "RFID-MR-03", species: "Mrigal", pond: "Pond C - Stocking", gender: "Mixed", date: "2026-04-01", supplier: "Harihar Seed Center", status: "Monitored" },
      { id: "B004", tag: "RFID-GC-04", species: "Grass Carp", pond: "Pond D - Breeding", gender: "Mixed", date: "2026-04-10", supplier: "Gurdaspur Hatchery", status: "Healthy" },
      { id: "B005", tag: "RFID-CC-05", species: "Common Carp", pond: "Pond E - Growout 2", gender: "Mixed", date: "2026-04-15", supplier: "Nabha Fish Farms", status: "Healthy" }
    ],
    devices: [
      { id: "D001", name: "Pond A Node 1", factoryId: "DEV-784-A1", pond: "Pond A - Nursery", firmware: "v2.1.4", installDate: "2026-01-15", lastSeen: "2 min ago", status: "Online" },
      { id: "D002", name: "Pond B Node 1", factoryId: "DEV-320-B1", pond: "Pond B - Growout", firmware: "v2.1.4", installDate: "2026-01-20", lastSeen: "Just now", status: "Online" },
      { id: "D003", name: "Pond C Node 1", factoryId: "DEV-109-C1", pond: "Pond C - Stocking", firmware: "v2.1.2", installDate: "2026-02-12", lastSeen: "1 hour ago", status: "Offline" },
      { id: "D004", name: "Pond D Node 1", factoryId: "DEV-450-D1", pond: "Pond D - Breeding", firmware: "v2.1.4", installDate: "2026-02-28", lastSeen: "5 min ago", status: "Online" },
      { id: "D005", name: "Pond E Node 1", factoryId: "DEV-991-E1", pond: "Pond E - Growout 2", firmware: "v2.1.4", installDate: "2026-03-05", lastSeen: "12 min ago", status: "Online" }
    ],
    sensors: [
      { id: "SENS-01", name: "Pond A DO Probe", type: "Dissolved Oxygen", area: "Pond A - Nursery", device: "Pond A Node 1", factoryId: "SEN-DO-801", installDate: "2026-01-15", status: "Active" },
      { id: "SENS-02", name: "Pond A Temp Sensor", type: "Temperature", area: "Pond A - Nursery", device: "Pond A Node 1", factoryId: "SEN-TE-802", installDate: "2026-01-15", status: "Active" },
      { id: "SENS-03", name: "Pond A pH Sensor", type: "pH Level", area: "Pond A - Nursery", device: "Pond A Node 1", factoryId: "SEN-PH-803", installDate: "2026-01-15", status: "Active" },
      { id: "SENS-04", name: "Pond B DO Probe", type: "Dissolved Oxygen", area: "Pond B - Growout", device: "Pond B Node 1", factoryId: "SEN-DO-804", installDate: "2026-01-20", status: "Active" },
      { id: "SENS-05", name: "Pond B Temp Sensor", type: "Temperature", area: "Pond B - Growout", device: "Pond B Node 1", factoryId: "SEN-TE-805", installDate: "2026-01-20", status: "Active" },
      { id: "SENS-06", name: "Pond B pH Sensor", type: "pH Level", area: "Pond B - Growout", device: "Pond B Node 1", factoryId: "SEN-PH-806", installDate: "2026-01-20", status: "Active" },
      { id: "SENS-07", name: "Pond C DO Probe", type: "Dissolved Oxygen", area: "Pond C - Stocking", device: "Pond C Node 1", factoryId: "SEN-DO-807", installDate: "2026-02-12", status: "Inactive" },
      { id: "SENS-08", name: "Pond C pH Sensor", type: "pH Level", area: "Pond C - Stocking", device: "Pond C Node 1", factoryId: "SEN-PH-808", installDate: "2026-02-12", status: "Inactive" }
    ],
    alertRules: [
      { id: "AR001", name: "Critical Dissolved Oxygen Drop", sensor: "Dissolved Oxygen", minVal: 3.5, maxVal: 15.0, severity: "Critical", enabled: true },
      { id: "AR002", name: "High Water Temp Threshold", sensor: "Temperature", minVal: 10.0, maxVal: 34.0, severity: "Warning", enabled: true },
      { id: "AR003", name: "Acidic Water pH Alert", sensor: "pH Level", minVal: 6.0, maxVal: 9.0, severity: "Critical", enabled: true },
      { id: "AR004", name: "Low Water Temp Alert", sensor: "Temperature", minVal: 12.0, maxVal: 35.0, severity: "Warning", enabled: false }
    ],
    incidents: [
      { id: "INC001", sensor: "Pond C DO Probe", breach: "DO at 2.8 mg/L (Min: 3.5)", severity: "Critical", time: "10 mins ago", acknowledged: false },
      { id: "INC002", sensor: "Pond A Temp Sensor", breach: "Temp at 34.8°C (Max: 34.0)", severity: "Warning", time: "2 hours ago", acknowledged: false },
      { id: "INC003", sensor: "Pond E pH Sensor", breach: "pH level at 5.8 (Min: 6.0)", severity: "Critical", time: "1 day ago", acknowledged: true }
    ],
    staff: [
      { id: "ST001", name: "Suresh Kumar", farm: "Punjab Aqua Farm", type: "Supervisor", designation: "Hatchery Lead", supervisor: "Rajesh Kumar", contact: "85290 12345", email: "suresh@sehdaar.com", status: "Active" },
      { id: "ST002", name: "Manpreet Singh", farm: "Punjab Aqua Farm", type: "Worker", designation: "Feeding Staff", supervisor: "Suresh Kumar", contact: "85290 67890", email: "manpreet@sehdaar.com", status: "Active" },
      { id: "ST003", name: "Harpreet Singh", farm: "Malwa Fish Farm", type: "Manager", designation: "Regional Manager", supervisor: "Arjun Mohil", contact: "85274 99999", email: "harpreet@sehdaar.com", status: "Active" },
      { id: "ST004", name: "Gurjit Kaur", farm: "Sehdaar Breeding Ground", type: "Supervisor", designation: "Water Quality Officer", supervisor: "Suresh Singh", contact: "85290 44444", email: "gurjit@sehdaar.com", status: "Active" },
      { id: "ST005", name: "Baldev Raj", farm: "Sehdaar Breeding Ground", type: "Worker", designation: "Aerator Operator", supervisor: "Gurjit Kaur", contact: "85290 55555", email: "baldev@sehdaar.com", status: "Active" }
    ],
    jobs: [
      { id: "J001", code: "FEED-ROUTINE", title: "Standard Pond Feeding", department: "Operations", cycleDays: 1, baseWage: 350, status: "Active" },
      { id: "J002", code: "AERATOR-CHECK", title: "Aerator Maintenance Check", department: "Engineering", cycleDays: 7, baseWage: 450, status: "Active" },
      { id: "J003", code: "WATER-TEST", title: "Chemical Water Testing Kit", department: "Science", cycleDays: 3, baseWage: 500, status: "Active" },
      { id: "J004", code: "NETTING-SAMPLING", title: "Fish Weight Biometric Netting", department: "Operations", cycleDays: 30, baseWage: 600, status: "Active" },
      { id: "J005", code: "POND-CLEANING", title: "Sludge & Weed Extraction", department: "Maintenance", cycleDays: 90, baseWage: 1200, status: "Active" }
    ],
    tasks: [
      { id: "T001", title: "Nursery Feed Run A", staff: "Manpreet Singh", jobType: "Standard Pond Feeding", pond: "Pond A - Nursery", deadline: "Today 14:00", wage: 350, status: "Pending" },
      { id: "T002", title: "pH Sensor Calibrate", staff: "Gurjit Kaur", jobType: "Chemical Water Testing Kit", pond: "Pond C - Stocking", deadline: "2026-07-20", wage: 500, status: "In Progress" },
      { id: "T003", title: "Weekly Aerator Grease", staff: "Baldev Raj", jobType: "Aerator Maintenance Check", pond: "Pond B - Growout", deadline: "2026-07-22", wage: 450, status: "Completed" }
    ],
    medical: [
      { id: "M001", date: "2026-07-02", pond: "Pond C - Stocking", species: "Mrigal", issue: "Tail Fin Rot symptoms detected", severity: "Medium", treatment: "Salt Bath & Potassium Permanganate dose", resolved: false },
      { id: "M002", date: "2026-06-25", pond: "Pond A - Nursery", species: "Rohu", issue: "Argulus (Lice) outbreak", severity: "High", treatment: "Aeration increase + Organophosphate application", resolved: true },
      { id: "M003", date: "2026-06-18", pond: "Pond E - Growout 2", species: "Common Carp", issue: "Fungal Gill lesions observed", severity: "High", treatment: "Quarantine affected stock & Copper Sulfate spray", resolved: true }
    ],
    visitors: [
      { id: "V001", name: "Dr. Sandeep Pathak", company: "Punjab Fisheries Dept", contact: "98120 54321", purpose: "Government Inspection", date: "2026-07-15", timeIn: "10:30 AM", timeOut: "01:00 PM", host: "Rajesh Kumar", notes: "Satisfied with Pond A and Pond B water metrics" },
      { id: "V002", name: "Amandeep Brar", company: "Brar Distributors", contact: "98721 09876", purpose: "Commercial Purchase", date: "2026-07-16", timeIn: "02:00 PM", timeOut: "03:45 PM", host: "Harpreet Singh", notes: "Negotiated supply rates for Rohu bulk sale" }
    ],
    feedback: [
      { id: "FB01", visitor: "Dr. Sandeep Pathak", date: "2026-07-15", ref: "V001", note: "Water quality standards are strictly maintained. Commendable aerator setup." },
      { id: "FB02", visitor: "Amandeep Brar", date: "2026-07-16", ref: "V002", note: "Rohu sample size looks excellent. Logistics layout is very organized." }
    ]
  };

  // Safe loading helper from localStorage
  const load = (key) => {
    try {
      const data = localStorage.getItem(`sehdaar_data_${key}`);
      return data ? JSON.parse(data) : DEFAULTS[key];
    } catch (e) {
      console.error(`Error loading key: ${key}`, e);
      return DEFAULTS[key];
    }
  };

  // Safe saving helper to localStorage
  const save = (key, data) => {
    try {
      localStorage.setItem(`sehdaar_data_${key}`, JSON.stringify(data));
      // Dispatch custom event to notify listeners of changes
      window.dispatchEvent(new CustomEvent('sehdaar-data-changed', { detail: { key, data } }));
    } catch (e) {
      console.error(`Error saving key: ${key}`, e);
    }
  };

  // Initialize DB if not present
  Object.keys(DEFAULTS).forEach(key => {
    if (!localStorage.getItem(`sehdaar_data_${key}`)) {
      save(key, DEFAULTS[key]);
    }
  });

  // --- CRUD WRAPPER HELPER ENGINE ---
  const createCollectionAPI = (key, idPrefix = "ID") => {
    return {
      getAll: () => load(key),
      getById: (id) => load(key).find(item => item.id === id),
      add: (item) => {
        const list = load(key);
        const newId = `${idPrefix}${String(list.length + 1).padStart(3, '0')}`;
        const newItem = { id: newId, ...item };
        list.push(newItem);
        save(key, list);
        return newItem;
      },
      update: (id, updatedFields) => {
        const list = load(key);
        const idx = list.findIndex(item => item.id === id);
        if (idx !== -1) {
          list[idx] = { ...list[idx], ...updatedFields };
          save(key, list);
          return list[idx];
        }
        return null;
      },
      delete: (id) => {
        const list = load(key);
        const filtered = list.filter(item => item.id !== id);
        save(key, filtered);
        return true;
      }
    };
  };

  return {
    farms: createCollectionAPI("farms", "F"),
    ponds: createCollectionAPI("ponds", "P"),
    species: createCollectionAPI("species", "S"),
    fish: createCollectionAPI("fish", "B"),
    devices: createCollectionAPI("devices", "D"),
    sensors: createCollectionAPI("sensors", "SENS"),
    alertRules: createCollectionAPI("alertRules", "AR"),
    incidents: createCollectionAPI("incidents", "INC"),
    staff: createCollectionAPI("staff", "ST"),
    jobs: createCollectionAPI("jobs", "J"),
    tasks: createCollectionAPI("tasks", "T"),
    medical: createCollectionAPI("medical", "M"),
    visitors: createCollectionAPI("visitors", "V"),
    feedback: createCollectionAPI("feedback", "FB"),

    // Custom quick resets for demonstrations
    resetToDefaults: () => {
      Object.keys(DEFAULTS).forEach(key => {
        save(key, DEFAULTS[key]);
      });
      location.reload();
    }
  };
})();

// Export global to window scope
window.appState = AppState;
