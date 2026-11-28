# --- Imports ---
import streamlit as st
import pandas as pd
import os
from PIL import Image

# --- Config, Styling & Some initiaitons ---
st.set_page_config(page_title="Mayur Electronics and Electricals", layout="wide")
ADMIN_PASSWORD = st.secrets["password"]

CSV_FILE = 'inventory.csv'
IMG_DIR = 'product_images'

# Initialize Session States
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False                 # Remembers if user is logged in
if 'viewing_login' not in st.session_state:
    st.session_state['viewing_login'] = False             # Remembers if user on log in page

# Initialize CSV, paths if they doesn't exist
if not os.path.exists(CSV_FILE):
    df = pd.DataFrame(columns=['Name', 'Status', 'MRP', 'Image_Path'])
    df.to_csv(CSV_FILE, index=False)

if not os.path.exists(IMG_DIR):
    os.makedirs(IMG_DIR)

# --- DATA FUNCTIONS ---
def get_data():
    return pd.read_csv(CSV_FILE, keep_default_na=False)

def save_data(df):
    df.to_csv(CSV_FILE, index=False)

def is_valid_image(uploaded_file):
    if uploaded_file.size > 1 * 1024 * 1024:
        st.error("Image size must be less than 1 MB. Please upload a smaller image.")
        return False
    return True

def add_item(name, status, mrp, img_file):
    ''' Add a new item in inventory'''
    # Save image
    img_path = os.path.join(IMG_DIR, img_file.name)
    with open(img_path, "wb") as f:
        f.write(img_file.getbuffer())
    
    # Append and save updated data
    df = get_data()
    new_row = pd.DataFrame([[name, status, mrp, img_path]], columns=df.columns)
    df = pd.concat([df, new_row], ignore_index=True)
    save_data(df)

def process_image(uploaded_file, product_name):
    """Resizes image and pads it into a square to ensure perfect alignment."""
    img = Image.open(uploaded_file)
    img.convert("RGB") # Ensures consistent color mode
    
    # 1. Resize the image to fit within a square while keeping aspect ratio
    size = (800, 800)
    img.thumbnail(size, Image.Resampling.LANCZOS)
    
    # 2. Center the image on a new white background square
    new_img = Image.new("RGB", size, (255, 255, 255))
    upper_left = (
        (size[0] - img.size[0]) // 2,
        (size[1] - img.size[1]) // 2
    )
    new_img.paste(img, upper_left)
    
    # 3. Save with the product name
    ext = "jpg" # Forcing jpg for consistency
    clean_name = product_name.replace(" ", "_")
    filename = f"{clean_name}.{ext}"
    path = os.path.join(IMG_DIR, filename)
    new_img.save(path, "JPEG", quality=85, optimize=True)
    return path

# --- DYNAMIC SIDEBAR ---
st.sidebar.title("Mayur Electronics")

# If logged in, they see admin options. If not, only the Catalog.
menu_options = ["View Catalog"]
if st.session_state['logged_in']:
    menu_options.append("Manage Inventory")

menu = st.sidebar.radio("Go to", menu_options)
st.sidebar.divider()

# Login/Logout Toggle
if not st.session_state['logged_in']:
    if st.sidebar.button("Admin Access"):
        st.session_state['viewing_login'] = True
        st.rerun()
else:
    if st.sidebar.button("Log Out"):
        st.session_state['logged_in'] = False
        st.session_state['viewing_login'] = False
        st.rerun()

# --- PAGE LOGIC ---
# LOGIN PAGE
if st.session_state['viewing_login'] and not st.session_state['logged_in']:
    st.title("Admin Login")
    with st.form("login_form"):
        pwd = st.text_input("Password", type="password")
        if st.form_submit_button("Submit"):
            if pwd == ADMIN_PASSWORD:
                st.session_state['logged_in'] = True
                st.session_state['viewing_login'] = False
                st.success("Access Granted!")
                st.rerun()
            else:
                st.error("Invalid Password")
    if st.button("Cancel"):
        st.session_state['viewing_login'] = False
        st.rerun()

# Public: Catalog page
elif menu == "View Catalog":
    st.title("Catalog")
    df = get_data()
    
    if df.empty:
        st.warning("Catalog is empty.")
    else:
        # Search Bar
        search = st.text_input("Search products...", "")
        filtered_df = df[df['Name'].str.contains(search, case=False)]

        cols = st.columns(4, vertical_alignment="center") # 4 items per row
        for i, row in filtered_df.iterrows():
            with cols[i % 4]:
                st.image(row['Image_Path'], use_container_width=True)
                st.subheader(row['Name'])
                if str(row['MRP']).upper() == "N/A":
                    st.write("**MRP:** N/A")
                else:
                    st.write(f"**MRP:** ₹ {float(row['MRP']):.2f}")
                if row['Status'] == "In Stock": # Visual Stock Indicator
                    st.success("In Stock")
                elif row['Status'] == "Out of Stock":
                    st.error("Out of Stock")
                else:
                    st.info("Stock Status: N/A")
                
                st.markdown("---")

# ADMIN: Manage inventory
elif menu == "Manage Inventory" and st.session_state['logged_in']:
    st.title("Inventory Manager")
    df = get_data()
    
    tab1, tab2 = st.tabs(["Add New", "Edit / Delete"])

    # --- TAB 1: ADD NEW ---
    with tab1:
        with st.form("add_form", clear_on_submit=True):
            name = st.text_input("Product Name")
            status = st.selectbox("Status", ["In Stock", "Out of Stock", "N/A"])
            mrp_type = st.selectbox("MRP", ["Enter Price", "N/A"])
            if mrp_type == "Enter Price":
                mrp = st.number_input("Enter MRP", min_value=0.0, step=0.01, format="%.2f")
            else:
                mrp = "N/A"
            img = st.file_uploader("Upload Image", type=['jpg', 'png', 'jpeg'])
            
            if st.form_submit_button("Add Product"):
                if name and img and is_valid_image(img):
                    if name.lower() in df['Name'].str.lower().values:
                        st.error(f"Error: Product '{name}' already exists!")
                    else:
                        img_path = process_image(img, name)
                        new_row = pd.DataFrame([[name, status, mrp, img_path]], columns=df.columns)
                        df = pd.concat([df, new_row], ignore_index=True)
                        save_data(df)
                        st.success(f"Successfully added {name}")
                        st.rerun()
                else:
                    st.error("Missing Name or Image")

    # --- TAB 2: EDIT / DELETE ---
    with tab2:
        if df.empty:
            st.info("No products to edit.")
        else:
            selected_product = st.selectbox("Select Product to Update", df['Name'].tolist())
            product_index = df[df['Name'] == selected_product].index[0]
            current_row = df.iloc[product_index]

            st.write(f"**Current Status:** {current_row['Status']}")
            st.image(current_row['Image_Path'], width=150)

            col1, col2 = st.columns(2)
            with col1:
                # MRP selection
                current_mrp = str(current_row['MRP'])

                mrp_type = st.selectbox("Update MRP", 
                                        ["Enter Price", "N/A"], 
                                        index=1 if current_mrp.upper() == "N/A" else 0
                                        )

                if mrp_type == "Enter Price":
                    try:
                        default_price = float(current_mrp) if current_mrp.upper() != "N/A" else 0.0
                    except ValueError:
                        default_price = 0.0
                    new_price = st.number_input("New Price", min_value=0.0, value=default_price, step=0.01, format="%.2f")
                else:
                    new_price = "N/A"

                # Stock status selection
                status_options = ["In Stock", "Out of Stock", "N/A"]
                current_status = current_row['Status']

                new_status = st.selectbox("Update Status", 
                                            status_options, 
                                            index=status_options.index(current_status) if current_status in status_options else 2
                                        )

                new_img = st.file_uploader("Replace Image (Optional)", type=['jpg', 'png', 'jpeg'])
            
            with col2:
                st.write("### Actions")
                if st.button("Save Changes"):
                    if new_img and not is_valid_image(new_img):
                        st.stop()
                    df.at[product_index, 'Status'] = new_status
                    df.at[product_index, 'MRP'] = new_price
                    if new_img:
                        new_img_path = os.path.join(IMG_DIR, new_img.name)
                        with open(new_img_path, "wb") as f:
                            f.write(new_img.getbuffer())
                        df.at[product_index, 'Image_Path'] = new_img_path
                    
                    save_data(df)
                    st.success("Updated successfully!")
                    st.rerun()

                if st.checkbox(f"Confirm Delete {selected_product}"):
                    if st.button("Delete", type="primary"):
                        # Delete the file from folder
                        if os.path.exists(df.at[product_index, 'Image_Path']):
                            os.remove(df.at[product_index, 'Image_Path'])
                        df = df.drop(product_index)
                        save_data(df)
                        st.rerun()
