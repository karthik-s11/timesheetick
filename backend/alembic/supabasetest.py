def seed():
    print("Starting Direct Terminal Seed...")
    # 1. Ensure Roles exist (using the names from your frontend logic)
    run_query("INSERT INTO roles (name) VALUES ('Admin'), ('Manager'), ('Member') ON CONFLICT (name) DO NOTHING;")
    
    # 2. Get the Admin Role ID (usually 1, but this is safer)
    print("Fetching Admin Role ID...")
    
    # 3. Create Admin User with the correct 'name' column
    # Note: Using 'Admin User' as a single string for the 'name' column
    run_query("""
        INSERT INTO users (email, password_hash, name, is_verified, role_id) 
        VALUES ('admin@tickmarks.com', 'placeholder_hash', 'Admin User', true, (SELECT id FROM roles WHERE name='Admin' LIMIT 1)) 
        ON CONFLICT (email) DO NOTHING;
    """)
    print("Seed process finished. You can now check the users table.")
