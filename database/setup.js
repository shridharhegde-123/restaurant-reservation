// Run this in MongoDB Compass or mongosh
use restaurant_reservation;

// Create indexes
db.users.createIndex({ "login_id": 1 }, { unique: true });

// Sample data (optional)
db.users.insertOne({
    login_id: "test@example.com",
    name: "Test User",
    password: "$2b$12$KIXpHChPkrWO....", // bcrypt hash of "password123"
    created_at: new Date()
});
