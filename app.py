# --- Imports ---
import io
import streamlit as st
import pandas as pd
import uuid
from PIL import Image
from supabase import create_client

# --- Config, Styling & Some initializations ---
st.set_page_config(page_title="Mayur Electronics and Electricals", layout="wide")
ADMIN_PASSWORD = st.secrets["password"]

TABLE_NAME = "inventory"
IMAGE_BUCKET = "uploads"
PRODUCT_COLUMNS = ["key_index", "Name", "Status", "MRP", "Image_Path"]

try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_SERVICE_ROLE_KEY = st.secrets["SUPABASE_SERVICE_ROLE_KEY"]
except KeyError:
    st.error(
        "Missing Supabase configuration. Add `supabase.url` and "
        "`supabase.service_role_key` to Streamlit secrets."
    )
    st.stop()

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

# Initialize Session States
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False                 # Remembers if user is logged in
if 'viewing_login' not in st.session_state:
    st.session_state['viewing_login'] = False             # Remembers if user on log in page

# --- DATA FUNCTIONS ---
def get_data():
    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .order("key_index")
        .execute()
    )
    return pd.DataFrame(response.data or [], columns=PRODUCT_COLUMNS)

def save_data(df):
    existing_df = get_data()
    existing_ids = set(existing_df["key_index"].dropna().astype(int))
    retained_ids = set(df["key_index"].dropna().astype(int))

    for key_index in existing_ids - retained_ids:
        supabase.table(TABLE_NAME).delete().eq("key_index", key_index).execute()

    for _, row in df.iterrows():
        product = {
            "Name": row["Name"],
            "Status": row["Status"],
            "MRP": str(row["MRP"]),
            "Image_Path": row["Image_Path"],
        }
        if pd.isna(row["key_index"]):
            supabase.table(TABLE_NAME).insert(product).execute()
        else:
            supabase.table(TABLE_NAME).update(product).eq(
                "key_index", int(row["key_index"])
            ).execute()

def is_valid_image(uploaded_file):
    if uploaded_file.size > 1 * 1024 * 1024:
        st.error("Image size must be less than 1 MB. Please upload a smaller image.")
        return False
    return True

def normalize_image_path(image_path):
    if pd.isna(image_path):
        return ""
    return str(image_path).replace("\\", "/").lstrip("/")

def get_image_url(image_path):
    storage_path = normalize_image_path(image_path)
    return supabase.storage.from_(IMAGE_BUCKET).get_public_url(storage_path)

def delete_image_if_unused(image_path, df):
    storage_path = normalize_image_path(image_path)
    if not storage_path.startswith("products/"):
        return
    remaining_paths = df["Image_Path"].map(normalize_image_path)
    if storage_path not in remaining_paths.values:
        supabase.storage.from_(IMAGE_BUCKET).remove([storage_path])

def upload_image(image_bytes):
    storage_path = f"products/{uuid.uuid4().hex}.jpg"
    supabase.storage.from_(IMAGE_BUCKET).upload(
        storage_path,
        image_bytes,
        {"content-type": "image/jpeg", "upsert": "true"},
    )
    return storage_path

def add_item(name, status, mrp, img_file):
    image_path = upload_image(process_image(img_file))
    supabase.table(TABLE_NAME).insert(
        {
            "Name": name,
            "Status": status,
            "MRP": str(mrp),
            "Image_Path": image_path,
        }
    ).execute()

def process_image(uploaded_file):
    """Resizes image and pads it into a square to ensure perfect alignment."""
    img = Image.open(uploaded_file).convert("RGB")
    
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
    
    # 3. Encode as JPEG for consistent storage
    image_buffer = io.BytesIO()
    new_img.save(image_buffer, "JPEG", quality=85, optimize=True)
    return upload_image(image_buffer.getvalue())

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
                st.image(get_image_url(row['Image_Path']), use_container_width=True)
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
                        img_path = process_image(img)
                        new_row = pd.DataFrame([[None, name, status, mrp, img_path]], columns=df.columns)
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
            st.image(get_image_url(current_row['Image_Path']), width=150)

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
                    old_image_path = df.at[product_index, 'Image_Path']
                    df.at[product_index, 'Status'] = new_status
                    df.at[product_index, 'MRP'] = new_price
                    if new_img:
                        df.at[product_index, 'Image_Path'] = process_image(new_img)
                    
                    save_data(df)
                    if new_img:
                        delete_image_if_unused(old_image_path, df)
                    st.success("Updated successfully!")
                    st.rerun()

                if st.checkbox(f"Confirm Delete {selected_product}"):
                    if st.button("Delete", type="primary"):
                        old_image_path = df.at[product_index, 'Image_Path']
                        df = df.drop(product_index)
                        save_data(df)
                        delete_image_if_unused(old_image_path, df)
                        st.rerun()
