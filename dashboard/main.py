import customtkinter as ctk
import websocket
import json
import threading
import sys
import os
from datetime import datetime
from PIL import Image, ImageFilter, ImageEnhance
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import secrets

# Configuration
ctk.set_appearance_mode("Dark")

# Colors
COLOR_BG = "#1d1d1d"           # Main Window Background (New)
COLOR_FRAME = "#282828"        # Secondary Background
COLOR_ACCENT = "#1663DE"       # Requested Blue (New)
COLOR_ACCENT_HOVER = "#1250B5" # Darker Blue
COLOR_TEXT = "#FFFFFF"
COLOR_TEXT_SEC = "#AAAAAA"
COLOR_SUCCESS = "#34C759"      # Mac Green
COLOR_ERROR = "#FF3B30"        # Mac Red

class DashboardApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("RAT Dashboard")
        self.geometry("1100x700")
        self.configure(fg_color=COLOR_BG)
        
        # Mac-like font
        self.font_main = ("SF Pro Display", 14) 
        self.font_bold = ("SF Pro Display", 14, "bold")
        self.font_header = ("SF Pro Display", 24, "bold")
        self.font_small = ("SF Pro Display", 12)

        self.ws = None
        self.ws_thread = None
        self.connected = False
        self.pcs = {} # pc_id -> widget
        self.bg_image_ref = None
        self.bg_label = None
        
        # Load background image
        self.bg_path = os.path.join(os.path.dirname(__file__), "app", "resources", "background.png")
        self.bg_pil = None
        if os.path.exists(self.bg_path):
            try:
                self.bg_pil = Image.open(self.bg_path)
            except Exception as e:
                print(f"Failed to load background: {e}")

        # Grid layout
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Handle resize for background
        self.bind("<Configure>", self.on_resize)

        # Container for screens
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=0, sticky="nsew", padx=0, pady=0) # Removed padding to let BG fill
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        self.show_login_screen()
        
    def on_resize(self, event):
        # Only handle resize of the main window (container)
        if event.widget == self:
            self.update_background()
            
    def update_background(self):
        # 1. Update Main Background
        win_w, win_h = self.winfo_width(), self.winfo_height()
        if win_w < 10: return # Startup quirk

        if self.bg_pil:
            # Efficient resize for main BG
            # Note: CTkImage handles scaling, but for our composite logic we need 'bg_resized' to match exactly.
            # So we manually resize for both.
            self.bg_resized = self.bg_pil.resize((win_w, win_h), Image.Resampling.LANCZOS)
            bg_ctk = ctk.CTkImage(self.bg_resized, size=(win_w, win_h))
            
            if self.bg_label:
                self.bg_label.configure(image=bg_ctk)
                self.bg_label.image = bg_ctk
            else:
                 self.bg_label = ctk.CTkLabel(self.container, text="", image=bg_ctk)
                 self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
                 
            # 2. Update Login Plate if visible
            if hasattr(self, 'login_frame') and self.login_frame.winfo_ismapped():
                self.update_login_plate(win_w, win_h)

    def update_login_plate(self, win_w, win_h):
        # Configuration
        frame_width = 450
        frame_height = 300 
        corner_radius = 40 
        
        try:
            # Calculate crop box
            x = (win_w - frame_width) // 2
            y = (win_h - frame_height) // 2
            
            if x < 0 or y < 0: return

            # 1. Original Crop 
            crop_orig = self.bg_resized.crop((x, y, x + frame_width, y + frame_height))
            
            # 2. Blurred version
            blur = crop_orig.filter(ImageFilter.GaussianBlur(25))
            
            # Darken
            enhancer = ImageEnhance.Brightness(blur)
            darkened = enhancer.enhance(0.5) 

            # 3. Mask for rounded corners
            mask = Image.new("L", (frame_width, frame_height), 0)
            from PIL import ImageDraw
            draw = ImageDraw.Draw(mask)
            # 180 = ~70% opaque
            draw.rounded_rectangle((0, 0, frame_width, frame_height), radius=corner_radius, fill=180)
            
            # 4. Composite
            final_plate = Image.composite(darkened, crop_orig, mask)
            
            plate_img = ctk.CTkImage(final_plate, size=(frame_width, frame_height))
            
            if hasattr(self, 'login_bg'):
                self.login_bg.configure(image=plate_img)
                self.login_bg.image = plate_img 
            else:
                self.login_bg = ctk.CTkLabel(self.container, text="", image=plate_img, fg_color="transparent")
                self.login_bg.place(relx=0.5, rely=0.5, anchor="center")
                self.login_frame.lift()
                
        except Exception as e:
            print(f"Plate Update Error: {e}")
            self.login_frame.configure(fg_color="#2B2B2B", corner_radius=corner_radius)

    def check_init(self):
        # Retry until window has size
        win_w, win_h = self.winfo_width(), self.winfo_height()
        if win_w > 100:
             print(f"Window Init Size: {win_w}x{win_h}")
             if self.bg_pil:
                 print("Background Image Loaded. Updating...")
                 self.update_background()
                 # Force plate update (winfo_ismapped may be False initially)
                 self.update_login_plate(win_w, win_h)
                 if hasattr(self, 'login_frame'):
                     self.login_frame.configure(fg_color="transparent")
             else:
                 print("Background Image NOT Loaded.")
        else:
             self.after(100, self.check_init)

    def show_login_screen(self):
        self.clear_container()
        
        # Init background placeholder if needed
        if not self.bg_label:
            self.bg_label = ctk.CTkLabel(self.container, text="", fg_color="black") # Black while loading
            self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)

        # Create transparent frame structure
        frame_width = 450
        frame_height = 300 
        
        # Placeholder for the glass image
        self.login_bg = ctk.CTkLabel(self.container, text="", fg_color="transparent")
        self.login_bg.place(relx=0.5, rely=0.5, anchor="center")

        # Actual content frame (Invisible container for inputs)
        self.login_frame = ctk.CTkFrame(self.container, width=frame_width, height=frame_height,
                                      fg_color="#2B2B2B", corner_radius=40, border_width=0) # Start visible fallback
        self.login_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        self.login_frame.grid_propagate(False) 
        self.login_frame.pack_propagate(False)
        
        # Delayed init to ensure size for blur
        self.after(100, self.check_init)

        # Content
        content_frame = ctk.CTkFrame(self.login_frame, fg_color="transparent")
        content_frame.pack(fill="both", expand=True, padx=40, pady=40)
        
        # Thinner inputs (height=28)
        self.entry_url = self.create_entry(content_frame, "WebSocket URL", "ws://localhost:8765/dash")
        self.entry_url.pack(pady=6, fill="x")

        self.entry_user = self.create_entry(content_frame, "Username")
        self.entry_user.pack(pady=6, fill="x")

        self.entry_pass = self.create_entry(content_frame, "Password", show="*")
        self.entry_pass.pack(pady=6, fill="x")

        self.entry_key = self.create_entry(content_frame, "Encryption Key (Hex)")
        self.entry_key.pack(pady=6, fill="x")

        self.lbl_status = ctk.CTkLabel(content_frame, text="", text_color=COLOR_ERROR, font=self.font_small, anchor="w")
        self.lbl_status.pack(pady=(5, 0), fill="x")

        # "Продолжить" Button
        # Smaller as requested
        self.btn_connect = ctk.CTkButton(self.login_frame, text="Продолжить", command=self.connect, 
                                       fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
                                       font=self.font_main, height=28, width=100, corner_radius=6)
        self.btn_connect.place(relx=1.0, rely=1.0, anchor="se", x=-30, y=-30)
        
    def create_entry(self, parent, placeholder, default=None, show=None):
        entry = ctk.CTkEntry(parent, placeholder_text=placeholder, height=28, # Thinner
                           fg_color="#1E1E1E", border_color="#333333", text_color=COLOR_TEXT,
                           placeholder_text_color="#666666", font=("SF Pro Display", 13), corner_radius=6)
        if default: entry.insert(0, default)
        if show: entry.configure(show=show)
        return entry

    def show_dashboard_screen(self, username):
        self.clear_container()
        
        # Top Bar
        top_bar = ctk.CTkFrame(self.container, height=60, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(0, 20))
        
        ctk.CTkLabel(top_bar, text="Connected Devices", font=("SF Pro Display", 28, "bold"), text_color=COLOR_TEXT).pack(side="left")
        
        user_badge = ctk.CTkFrame(top_bar, fg_color=COLOR_FRAME, corner_radius=20)
        user_badge.pack(side="right")
        ctk.CTkLabel(user_badge, text=f"👤 {username}", font=self.font_small, text_color=COLOR_TEXT_SEC).pack(padx=15, pady=5)
        
        # Table Header
        headers_frame = ctk.CTkFrame(self.container, height=40, fg_color=COLOR_FRAME, corner_radius=8)
        headers_frame.pack(fill="x", padx=0, pady=(0, 10))
        
        cols = [("", 60), ("Status", 80), ("Device Name", 200), ("IP Address", 150), ("Operating System", 250), ("Last Seen", 150)]
        
        for i, (col, width) in enumerate(cols):
            lbl = ctk.CTkLabel(headers_frame, text=col, font=("SF Pro Display", 12, "bold"), text_color=COLOR_TEXT_SEC, width=width, anchor="w")
            lbl.pack(side="left", padx=10)
        
        # Scrollable List
        self.pc_list_frame = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        self.pc_list_frame.pack(fill="both", expand=True)

    def clear_container(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    def connect(self):
        url = self.entry_url.get().strip()
        user = self.entry_user.get().strip()
        pwd = self.entry_pass.get().strip()
        key_hex = self.entry_key.get().strip()

        if not all([url, user, pwd, key_hex]):
            self.lbl_status.configure(text="All fields are required")
            return

        try:
            # Prepare encryption (Test key first)
            key = bytes.fromhex(key_hex)
            if len(key) != 32:
                 self.lbl_status.configure(text="Key must be 32 bytes (64 hex chars)")
                 return
            
            self.auth_payload = self.encrypt_auth(user, pwd, key)
            self.btn_connect.configure(state="disabled", text="Connecting...")
            
            # Start WS thread
            self.run_ws(url)
            
        except Exception as e:
            self.lbl_status.configure(text=f"Error: {e}")
            self.btn_connect.configure(state="normal", text="Connect")

    def encrypt_auth(self, username, password, key):
        iv = secrets.token_bytes(12)
        aesgcm = AESGCM(key)
        data = json.dumps({"username": username, "password": password}).encode()
        ciphertext = aesgcm.encrypt(iv, data, None)
        return json.dumps({
            "iv": iv.hex(),
            "ciphertext": ciphertext.hex()
        })

    def run_ws(self, url):
        def on_message(ws, message):
            self.after(0, self.handle_message, message)

        def on_error(ws, error):
            self.after(0, self.handle_error, str(error))

        def on_close(ws, close_status_code, close_msg):
            self.after(0, self.handle_close, close_status_code, close_msg)

        def on_open(ws):
            # Send Auth
            ws.send(self.auth_payload)

        self.ws = websocket.WebSocketApp(url,
                                         on_open=on_open,
                                         on_message=on_message,
                                         on_error=on_error,
                                         on_close=on_close)
        
        self.ws_thread = threading.Thread(target=self.ws.run_forever)
        self.ws_thread.daemon = True
        self.ws_thread.start()

    def handle_message(self, raw_msg):
        try:
            msg = json.loads(raw_msg)
            if msg['type'] == 'init':
                self.show_dashboard_screen(msg['user'])
                self.render_pcs(msg['pcs'])
            elif msg['type'] == 'pc_online':
                self.update_pc(msg)
            elif msg['type'] == 'pc_offline':
                self.update_pc_status(msg['pc_id'], False)
        except Exception as e:
            print(f"Msg Error: {e}")

    def handle_error(self, error):
        print(f"WS Error: {error}")
        if hasattr(self, 'lbl_status') and self.lbl_status.winfo_exists():
             self.lbl_status.configure(text=f"Connection Error")
             self.btn_connect.configure(state="normal", text="Connect")

    def handle_close(self, code, reason):
        print("WS Closed")
        if code == 4001:
            reason = "Authentication Failed"
        
        # If we are in dashboard, go back to login?
        # Or if we were connecting...
        self.show_login_screen()
        if hasattr(self, 'lbl_status') and self.lbl_status.winfo_exists():
             self.lbl_status.configure(text=f"Disconnected: {reason or 'Unknown'}")

    def render_pcs(self, pcs):
        for child in self.pc_list_frame.winfo_children():
            child.destroy()
        self.pcs = {}
        for pc in pcs:
            self.add_pc_row(pc)

    def add_pc_row(self, pc):
        pc_id = pc['pc_id']
        
        # If exists, remove first (re-render)
        if pc_id in self.pcs:
            self.pcs[pc_id].destroy()

        row = ctk.CTkFrame(self.pc_list_frame, fg_color=COLOR_FRAME, corner_radius=8)
        row.pack(fill="x", pady=4)
        
        self.pcs[pc_id] = row
        
        # Layout columns manually to match header
        # cols = [("", 60), ("Status", 80), ("Device Name", 200), ("IP Address", 150), ("Operating System", 250), ("Last Seen", 150)]
        
        # Icon
        icon_lbl = ctk.CTkLabel(row, text="🖥", font=("SF Pro Display", 20), width=60, anchor="center")
        icon_lbl.pack(side="left", padx=10, pady=10)

        # Status
        is_online = pc['is_online']
        status_color = COLOR_SUCCESS if is_online else COLOR_ERROR
        # Make a dot
        dot_canvas = ctk.CTkCanvas(row, width=12, height=12, bg=COLOR_FRAME, highlightthickness=0)
        dot_canvas.create_oval(2, 2, 10, 10, fill=status_color, outline="")
        
        # We need a frame for status to hold dot + text
        status_frame = ctk.CTkFrame(row, fg_color="transparent", width=80)
        status_frame.pack(side="left", padx=10)
        
        # Custom widget embedding for dot is tricky with pack side-by-side with fixed widths.
        # Let's use Grid inside row for better alignment.
        
        # Re-do row layout with Grid
        for widget in row.winfo_children(): widget.destroy()
        
        row.grid_columnconfigure(4, weight=1) # OS expands? Or Name? Let's make OS flexible
        
        # Icon
        ctk.CTkLabel(row, text="🖥", font=("SF Pro Display", 24), width=60).grid(row=0, column=0, padx=5, pady=10)
        
        # Status
        ctk.CTkLabel(row, text="●", font=("Arial", 16), text_color=status_color, width=20).grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(row, text="Online" if is_online else "Offline", font=self.font_small, text_color=status_color, width=60, anchor="w").grid(row=0, column=2, sticky="w")
        
        # Name
        name = pc.get('name') or pc_id
        ctk.CTkLabel(row, text=name, font=self.font_bold, width=200, anchor="w", text_color=COLOR_TEXT).grid(row=0, column=3, padx=10)
        
        # IP
        ip = pc.get('ip_address', 'Unknown')
        ctk.CTkLabel(row, text=ip, font=self.font_main, width=150, anchor="w", text_color=COLOR_TEXT_SEC).grid(row=0, column=4, padx=10)
        
        # OS
        os_info = pc.get('os_info', '')
        ctk.CTkLabel(row, text=os_info, font=self.font_main, width=250, anchor="w", text_color=COLOR_TEXT_SEC).grid(row=0, column=5, padx=10)

        # Last Seen
        last = pc.get('last_online', 'Now')
        ctk.CTkLabel(row, text=str(last), font=self.font_small, width=150, anchor="w", text_color=COLOR_TEXT_SEC).grid(row=0, column=6, padx=10)

    def update_pc(self, msg):
        pc = {
            'pc_id': msg['pc_id'],
            'is_online': True,
            'ip_address': msg.get('ip', 'Unknown'),
            'name': msg.get('info', {}).get('name'),
            'os_info': msg.get('info', {}).get('os_info'),
            'last_online': 'Now'
        }
        self.add_pc_row(pc)

    def update_pc_status(self, pc_id, is_online):
        if pc_id in self.pcs:
             # Just re-render nicely to update status color
             # Need to find data... simplified:
             # We assume we don't have full data stored in memory in this simple version, 
             # so we just hack the color change or ignore strict data consistency for now.
             # Better: iterate children.
             row = self.pcs[pc_id]
             children = row.winfo_children()
             # 1 is Dot, 2 is Text, 6 is Last Seen
             status_color = COLOR_SUCCESS if is_online else COLOR_ERROR
             children[1].configure(text_color=status_color)
             children[2].configure(text="Online" if is_online else "Offline", text_color=status_color)
             
             if not is_online:
                 children[6].configure(text=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

if __name__ == "__main__":
    print("""
                                d8b           
                      d8P   88P           
                   d888888Pd88            
  88bd88b d888b8b    ?88'  888  ?88   d8P 
  88P'  `d8P' ?88    88P   ?88  d88   88  
 d88     88b  ,88b   88b    88b ?8(  d88  
d88'     `?88P'`88b  `?8b    88b`?88P'?8b 
                                       )88
    Starting Dashboard...             ,d8P
                                   `?888P'

    """)
    app = DashboardApp()
    app.mainloop()
