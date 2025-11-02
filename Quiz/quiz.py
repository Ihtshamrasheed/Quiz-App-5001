import customtkinter as ctk
import random
import re
import json
import os
from copy import deepcopy
from datetime import datetime

# --- Data Persistence ---
DATA_FILE = "quizzes.json"
HISTORY_FILE = "quiz_history.json"

# --- Pre-defined Data (used as a fallback) ---
DEFAULT_QUIZZES = {
    "Python Basics": {
        "questions": [
            {"question": "What is the output of `print(2 ** 3)`?", "options": ["6", "8", "9", "12"], "answer": "8"},
            {"question": "Which keyword is used to define a function in Python?", "options": ["func", "def", "function", "define"], "answer": "def"},
        ]
    },
    "World Capitals": {
        "questions": [
            {"question": "What is the capital of Pakistan?", "options": ["Lahore", "Islamabad", "Karachi", "Peshawar"], "answer": "Islamabad"},
            {"question": "What is the capital of Japan?", "options": ["Kyoto", "Osaka", "Tokyo", "Hiroshima"], "answer": "Tokyo"}
        ]
    }
}

USERS = { "student": {"password": "123", "role": "Student"}, "teacher": {"password": "123", "role": "Instructor"} }

# --- Data Handling Functions ---
def save_json(file_path, data):
    """Saves data to a JSON file."""
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=4)

def load_quizzes():
    if not os.path.exists(DATA_FILE):
        save_json(DATA_FILE, DEFAULT_QUIZZES)
        return DEFAULT_QUIZZES
    try:
        with open(DATA_FILE, 'r') as f: return json.load(f)
    except (json.JSONDecodeError, IOError): return DEFAULT_QUIZZES

def load_history():
    if not os.path.exists(HISTORY_FILE): return []
    try:
        with open(HISTORY_FILE, 'r') as f: return json.load(f)
    except (json.JSONDecodeError, IOError): return []

QUIZZES = load_quizzes()
QUIZ_STATE = {}

def initialize_quiz_state():
    global QUIZ_STATE, QUIZZES
    QUIZZES = load_quizzes()
    QUIZ_STATE = deepcopy(QUIZZES)
    for quiz_data in QUIZ_STATE.values():
        if "questions" not in quiz_data: quiz_data["questions"] = []
        for question in quiz_data["questions"]: question["asked_count"] = 0

class ConfirmationDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, message, command, fonts):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.grab_set()
        
        self.command = command
        
        ctk.CTkLabel(self, text=message, font=fonts["body"]).pack(padx=20, pady=20)
        
        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.pack(pady=(0, 20))
        
        yes_button = ctk.CTkButton(button_frame, text="Yes", command=self.confirm, font=fonts["button"])
        yes_button.pack(side="left", padx=10)
        
        no_button = ctk.CTkButton(button_frame, text="No", command=self.destroy, font=fonts["button"])
        no_button.pack(side="left", padx=10)
        
        no_button.focus_set()

    def confirm(self):
        self.command()
        self.destroy()

class QuizApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Modern Quiz Application")
        self.geometry("1024x768")
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")

        self.FONTS = {
            "title": ctk.CTkFont(family="Roboto", size=36, weight="bold"),
            "h1": ctk.CTkFont(family="Roboto", size=28, weight="bold"),
            "h2": ctk.CTkFont(family="Roboto", size=22, weight="bold"),
            "body": ctk.CTkFont(family="Roboto", size=18),
            "button": ctk.CTkFont(family="Roboto", size=16, weight="bold"),
            "sidebar_button": ctk.CTkFont(family="Roboto", size=18),
        }

        initialize_quiz_state()
        self.current_user, self.current_role = None, None
        self.sidebar_buttons = []
        self.focused_sidebar_button_index = 0
        self.current_page_name = None

        self.main_container = ctk.CTkFrame(self); self.main_container.pack(side="top", fill="both", expand=True)
        self.main_container.grid_rowconfigure(0, weight=1); self.main_container.grid_columnconfigure(1, weight=1)

        self.sidebar_frame = ctk.CTkFrame(self.main_container, width=250, corner_radius=0)
        self.content_frame = ctk.CTkFrame(self.main_container, corner_radius=0, fg_color="transparent")
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        self.content_frame.grid_rowconfigure(0, weight=1); self.content_frame.grid_columnconfigure(0, weight=1)

        self.frames = {}
        for F in (LoginFrame, MainMenuFrame, QuizFrame, ResultsFrame, BulkAddFrame, ReviewFrame, HistoryFrame):
            frame = F(parent=self.content_frame, controller=self)
            self.frames[F.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)

        self.show_frame("LoginFrame")
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self): save_json(DATA_FILE, QUIZZES); self.destroy()
        
    def show_main_interface(self):
        for widget in self.sidebar_frame.winfo_children(): widget.destroy()
        self.sidebar_buttons.clear()

        self.sidebar_frame.grid(row=0, column=0, sticky="nsw"); self.sidebar_frame.grid_rowconfigure(4, weight=1)
        
        ctk.CTkLabel(self.sidebar_frame, text="QuizApp", font=self.FONTS["h1"]).grid(row=0, column=0, padx=20, pady=(20, 10))
        
        quizzes_btn = ctk.CTkButton(self.sidebar_frame, text="Quizzes", font=self.FONTS["sidebar_button"], command=lambda: self.navigate_with_warning("MainMenuFrame"))
        quizzes_btn.grid(row=1, column=0, padx=20, pady=10)
        self.sidebar_buttons.append(quizzes_btn)

        history_btn = ctk.CTkButton(self.sidebar_frame, text="History", font=self.FONTS["sidebar_button"], command=lambda: self.navigate_with_warning("HistoryFrame"))
        history_btn.grid(row=2, column=0, padx=20, pady=10)
        self.sidebar_buttons.append(history_btn)
        
        if self.current_role == "Instructor":
            add_q_btn = ctk.CTkButton(self.sidebar_frame, text="Add Questions", font=self.FONTS["sidebar_button"], command=lambda: self.navigate_with_warning("BulkAddFrame"))
            add_q_btn.grid(row=3, column=0, padx=20, pady=10)
            self.sidebar_buttons.append(add_q_btn)
        
        self.theme_switch = ctk.CTkSwitch(self.sidebar_frame, text="Dark Mode", font=self.FONTS["body"], command=lambda: ctk.set_appearance_mode("Dark" if self.theme_switch.get() else "Light"))
        self.theme_switch.grid(row=5, column=0, padx=20, pady=10, sticky="s")
        self.sidebar_buttons.append(self.theme_switch)
        self.theme_switch.select() if ctk.get_appearance_mode() == "Dark" else self.theme_switch.deselect()
        
        logout_btn = ctk.CTkButton(self.sidebar_frame, text="Logout", font=self.FONTS["sidebar_button"], command=lambda: self.navigate_with_warning("Logout"))
        logout_btn.grid(row=6, column=0, padx=20, pady=(10,20), sticky="s")
        self.sidebar_buttons.append(logout_btn)
        
        for i, btn in enumerate(self.sidebar_buttons):
            btn.bind("<Up>", self.navigate_sidebar_up)
            btn.bind("<Down>", self.navigate_sidebar_down)
            btn.bind("<Return>", lambda e, b=btn: b.invoke())
        
        self.show_frame("MainMenuFrame")

    def navigate_sidebar(self, direction):
        if not self.sidebar_buttons: return
        current_focus = self.focus_get()
        try:
            current_index = self.sidebar_buttons.index(current_focus)
            new_index = (current_index + direction) % len(self.sidebar_buttons)
        except ValueError:
            new_index = 0
        self.sidebar_buttons[new_index].focus_set()

    def navigate_sidebar_up(self, e): self.navigate_sidebar(-1); return "break"
    def navigate_sidebar_down(self, e): self.navigate_sidebar(1); return "break"

    def logout(self):
        self.sidebar_frame.grid_forget(); self.current_user, self.current_role = None, None
        self.show_frame("LoginFrame")

    def navigate_with_warning(self, target):
        if self.current_page_name == "QuizFrame":
            action = self.logout if target == "Logout" else lambda: self.show_frame(target)
            msg = "Are you sure you want to logout? Your quiz progress will be lost." if target == "Logout" else "Are you sure you want to leave? Your quiz progress will be lost."
            ConfirmationDialog(self, "Warning", msg, action, self.FONTS)
        else:
            if target == "Logout": self.logout()
            else: self.show_frame(target)

    def show_frame(self, page_name, **kwargs):
        if self.current_page_name == "QuizFrame" and page_name != "QuizFrame":
            self.frames["QuizFrame"].stop_timer()

        self.current_page_name = page_name
        self.content_frame.grid(row=0, column=0, columnspan=2, sticky="nsew") if page_name == "LoginFrame" else self.content_frame.grid(row=0, column=1, columnspan=1, sticky="nsew")
        frame = self.frames[page_name]
        if hasattr(frame, 'on_show'): frame.on_show(**kwargs)
        frame.tkraise()
        if hasattr(frame, 'setup_keyboard_nav'): self.after(100, frame.setup_keyboard_nav)

    def add_new_questions(self, quiz_title, new_questions):
        if quiz_title not in QUIZZES: QUIZZES[quiz_title] = {"questions": []}
        QUIZZES[quiz_title]["questions"].extend(new_questions)
        save_json(DATA_FILE, QUIZZES); initialize_quiz_state()

    def save_quiz_result(self, quiz_title, score, total):
        history = load_history()
        history.append({
            "quiz_title": quiz_title, "score": score, "total": total,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        save_json(HISTORY_FILE, history)

# --- All Frame classes below ---
class LoginFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.card = ctk.CTkFrame(self); self.card.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(self.card, text="Quiz Application Login", font=controller.FONTS["title"]).pack(padx=60, pady=(50, 20))
        self.username_entry = ctk.CTkEntry(self.card, placeholder_text="Username", width=300, height=40, font=controller.FONTS["body"])
        self.username_entry.pack(padx=50, pady=10)
        self.password_entry = ctk.CTkEntry(self.card, placeholder_text="Password", show="*", width=300, height=40, font=controller.FONTS["body"])
        self.password_entry.pack(padx=50, pady=10)
        self.login_button = ctk.CTkButton(self.card, text="Login", command=self.login, width=300, height=40, font=controller.FONTS["button"])
        self.login_button.pack(padx=50, pady=20)
        self.error_label = ctk.CTkLabel(self.card, text="", text_color="red", font=controller.FONTS["body"])
        self.error_label.pack(padx=50, pady=(0, 50))
        self.password_entry.bind("<Return>", lambda e: self.login())
        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus_set())
    
    def on_show(self, **kwargs): pass
    def setup_keyboard_nav(self): self.username_entry.focus_set()
    def login(self):
        u, p = self.username_entry.get(), self.password_entry.get()
        if u in USERS and USERS[u]["password"] == p:
            self.controller.current_user, self.controller.current_role = u, USERS[u]["role"]
            self.error_label.configure(text=""); self.controller.show_main_interface()
        else: self.error_label.configure(text="Invalid username or password.")

class MainMenuFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.grid_columnconfigure(0, weight=1); self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(self, text="Available Quizzes", font=controller.FONTS["h1"]).grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.scrollable_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scrollable_frame.grid(row=1, column=0, sticky="nsew")
        self.quiz_cards, self.focused_card_index, self.num_columns = [], 0, 3
        
        self.bind("<Up>", self.navigate_up); self.bind("<Down>", self.navigate_down)
        self.bind("<Left>", self.navigate_left); self.bind("<Right>", self.navigate_right)
        self.bind("<Return>", self.activate_focused_card)

    def on_show(self, **kwargs):
        for widget in self.scrollable_frame.winfo_children(): widget.destroy()
        self.quiz_cards.clear()
        for i, quiz_title in enumerate(QUIZZES.keys()):
            row, col = divmod(i, self.num_columns)
            card = ctk.CTkButton(self.scrollable_frame, text=quiz_title, height=140, font=self.controller.FONTS["h2"], border_width=0, border_color="#3498DB", command=lambda q=quiz_title: self.open_practice_dialog(q))
            card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
            self.scrollable_frame.grid_columnconfigure(col, weight=1)
            card.bind("<Enter>", lambda e, index=i: self.set_focused_card(index))
            self.quiz_cards.append(card)
        self.focused_card_index = -1 
    
    def set_focused_card(self, new_index):
        if self.focused_card_index != -1 and self.quiz_cards and self.focused_card_index < len(self.quiz_cards):
            self.quiz_cards[self.focused_card_index].configure(border_width=0)
        self.focused_card_index = new_index
        if self.focused_card_index != -1 and self.quiz_cards:
            self.quiz_cards[self.focused_card_index].configure(border_width=2)
        
    def setup_keyboard_nav(self): self.focus_set(); self.quiz_cards and self.set_focused_card(0)
    def navigate_grid(self, row_change, col_change):
        if not self.quiz_cards: return
        r, c = divmod(self.focused_card_index, self.num_columns)
        new_index = (r + row_change) * self.num_columns + (c + col_change)
        if 0 <= new_index < len(self.quiz_cards): self.set_focused_card(new_index)

    def activate_focused_card(self, event=None):
        if self.quiz_cards and self.focused_card_index != -1: self.quiz_cards[self.focused_card_index].invoke()

    def open_practice_dialog(self, quiz_title):
        PracticeSelectionDialog(self, "Practice Options", quiz_title, self.controller, self.controller.FONTS)

    def navigate_up(self, e): self.navigate_grid(-1, 0)
    def navigate_down(self, e): self.navigate_grid(1, 0)
    def navigate_left(self, e): self.navigate_grid(0, -1)
    def navigate_right(self, e): self.navigate_grid(0, 1)

class QuizFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.grid_columnconfigure(0, weight=1); self.grid_rowconfigure(1, weight=1)
        
        self.timer_label = ctk.CTkLabel(self, text="", font=controller.FONTS["h2"])
        self.timer_label.grid(row=0, column=0, pady=(20,0), sticky="e")

        self.card = ctk.CTkFrame(self); self.card.grid(row=1, column=0, sticky="new", pady=20, padx=20)
        self.card.grid_columnconfigure(0, weight=1)
        self.question_label = ctk.CTkLabel(self.card, text="", font=controller.FONTS["h2"], wraplength=700, justify="left")
        self.question_label.grid(row=0, column=0, padx=40, pady=40, sticky="w")
        self.options_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.options_frame.grid(row=1, column=0, padx=40, pady=20, sticky="ew")
        self.nav_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.nav_frame.grid(row=2, column=0, padx=20, pady=20, sticky="se")
        self.quit_button = ctk.CTkButton(self.nav_frame, text="Quit Quiz", command=self.quit_quiz, fg_color="red", height=40, font=controller.FONTS["button"])
        self.quit_button.pack(side="left", padx=10)
        self.next_button = ctk.CTkButton(self.nav_frame, text="Next", command=self.next_question, height=40, font=controller.FONTS["button"])
        self.next_button.pack(side="left", padx=10)
        self.selected_option = ctk.StringVar(value="None"); self.option_buttons = []
        self.nav_buttons = [self.quit_button, self.next_button]
        self.focused_nav_button_index = 0
        for i, btn in enumerate(self.nav_buttons):
            btn.bind("<FocusIn>", lambda e, index=i: setattr(self, 'focused_nav_button_index', index))
            btn.bind("<Left>", self.navigate_nav_buttons); btn.bind("<Right>", self.navigate_nav_buttons)
        self.bind("<Return>", self.handle_return)
        self.bind("<Up>", self.navigate_options_up); self.bind("<Down>", self.navigate_options_down)
        self.timer_id = None

    def on_show(self, quiz_title):
        self.quiz_title, self.user_answers = quiz_title, []
        all_q = QUIZ_STATE.get(quiz_title, {}).get("questions", [])
        if all_q:
            min_asked = min((q.get("asked_count", 0) for q in all_q), default=0)
            eligible = [q for q in all_q if q.get("asked_count", 0) == min_asked]
            random.shuffle(eligible)
            self.questions_for_session = eligible[:10]
            for q in self.questions_for_session: q["asked_count"] = q.get("asked_count", 0) + 1
        else: self.questions_for_session = []
        self.current_question_index, self.score = 0, 0
        if self.questions_for_session: self.display_question()
        else: self.question_label.configure(text="No questions for this quiz."); self.controller.after(2000, lambda: self.controller.show_frame("MainMenuFrame"))

    def display_question(self):
        for widget in self.options_frame.winfo_children(): widget.destroy()
        self.option_buttons.clear()
        self.start_timer()
        q_data = self.questions_for_session[self.current_question_index]
        self.question_label.configure(text=f"{self.current_question_index + 1}. {q_data['question']}")
        options = random.sample(q_data["options"], len(q_data["options"]))
        self.selected_option.set("None")
        for i, option in enumerate(options):
            radio = ctk.CTkRadioButton(self.options_frame, text=option, variable=self.selected_option, value=option, font=self.controller.FONTS["body"])
            radio.pack(anchor="w", pady=10, padx=20, fill="x"); self.option_buttons.append(radio)
            radio.bind("<Tab>", lambda e, btn=self.nav_buttons[0]: btn.focus_set() or "break")
            radio.bind("<Shift-KeyPress-Tab>", lambda e, btn=self.nav_buttons[-1]: btn.focus_set() or "break")
        
        self.quit_button.bind("<Shift-KeyPress-Tab>", lambda e, rb=self.option_buttons[-1]: rb.focus_set() or "break")
        self.next_button.bind("<Tab>", lambda e, rb=self.option_buttons[0]: rb.focus_set() or "break")

        self.next_button.configure(text="Submit" if self.current_question_index == len(self.questions_for_session) - 1 else "Next")

    def start_timer(self):
        self.stop_timer(); self.remaining_time = 60; self.update_timer()

    def stop_timer(self):
        if self.timer_id: self.after_cancel(self.timer_id); self.timer_id = None

    def update_timer(self):
        self.timer_label.configure(text=f"Time: {self.remaining_time}")
        if self.remaining_time > 0:
            self.remaining_time -= 1; self.timer_id = self.after(1000, self.update_timer)
        else: self.next_question()

    def setup_keyboard_nav(self): self.focus_set(); self.option_buttons and self.option_buttons[0].focus_set()
    def navigate_options(self, d):
        if not self.option_buttons: return
        try: current_idx = self.option_buttons.index(self.focus_get())
        except ValueError: current_idx = -1 if d == 1 else 0
        new_idx = (current_idx + d) % len(self.option_buttons)
        self.option_buttons[new_idx].focus_set(); self.option_buttons[new_idx].invoke()
    def navigate_options_up(self, e): self.navigate_options(-1); return "break"
    def navigate_options_down(self, e): self.navigate_options(1); return "break"
    def navigate_nav_buttons(self, e):
        d = 1 if e.keysym == "Right" else -1
        new_idx = (self.focused_nav_button_index + d) % len(self.nav_buttons)
        self.nav_buttons[new_idx].focus_set(); return "break"

    def handle_return(self, e):
        focused = self.focus_get()
        if focused in self.nav_buttons: focused.invoke()
        else: self.next_question()

    def next_question(self):
        self.stop_timer()
        if self.selected_option.get() == "None" and self.remaining_time > 0:
            self.question_label.configure(text_color="red"); self.after(400, lambda: self.question_label.configure(text_color=ctk.ThemeManager.theme["CTkLabel"]["text_color"]))
            self.start_timer(); return

        q_data = self.questions_for_session[self.current_question_index]
        if self.selected_option.get() == q_data["answer"]: self.score += 1
        self.user_answers.append({"question": q_data["question"], "user_answer": self.selected_option.get(), "correct_answer": q_data["answer"]})
        if self.current_question_index < len(self.questions_for_session) - 1:
            self.current_question_index += 1; self.display_question(); self.controller.after(100, self.setup_keyboard_nav)
        else: 
            self.controller.save_quiz_result(self.quiz_title, self.score, len(self.questions_for_session))
            self.controller.show_frame("ResultsFrame", score=self.score, total=len(self.questions_for_session), user_answers=self.user_answers)
    
    def quit_quiz(self):
        self.stop_timer()
        ConfirmationDialog(self, "Quit Quiz?", "Are you sure you want to quit? Your progress will be lost.", lambda: self.controller.show_frame("MainMenuFrame"), fonts=self.controller.FONTS)

class ResultsFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller, self.user_answers = controller, []
        self.card = ctk.CTkFrame(self); self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.results_label = ctk.CTkLabel(self.card, text="Quiz Complete!", font=controller.FONTS["h1"])
        self.results_label.pack(padx=80, pady=(50, 10))
        self.score_label = ctk.CTkLabel(self.card, text="", font=controller.FONTS["h2"])
        self.score_label.pack(padx=80, pady=10)
        self.button_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.button_frame.pack(padx=80, pady=(30, 50))
        self.review_button = ctk.CTkButton(self.button_frame, text="Review Answers", command=self.review_answers, font=controller.FONTS["button"])
        self.review_button.pack(side="left", padx=10)
        self.menu_button = ctk.CTkButton(self.button_frame, text="Main Menu", command=lambda: controller.show_frame("MainMenuFrame"), font=controller.FONTS["button"])
        self.menu_button.pack(side="left", padx=10)
        self.nav_buttons = [self.review_button, self.menu_button]
        for i, btn in enumerate(self.nav_buttons):
            btn.bind("<FocusIn>", lambda e, index=i: setattr(self, 'focused_button_index', index))
            btn.bind("<Left>", self.navigate_left); btn.bind("<Right>", self.navigate_right)

    def on_show(self, score, total, user_answers):
        self.score_label.configure(text=f"Your score: {score} / {total}"); self.user_answers = user_answers
    def review_answers(self): self.controller.show_frame("ReviewFrame", user_answers=self.user_answers)
    def setup_keyboard_nav(self): self.focused_button_index = 0; self.nav_buttons[0].focus_set()
    def navigate(self, d): new_idx=(self.focused_button_index+d)%len(self.nav_buttons); self.nav_buttons[new_idx].focus_set()
    def navigate_left(self, e): self.navigate(-1)
    def navigate_right(self, e): self.navigate(1)

class ReviewFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.grid_columnconfigure(0, weight=1); self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(self, text="Answer Review", font=controller.FONTS["h1"]).grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.scrollable_frame = ctk.CTkScrollableFrame(self)
        self.scrollable_frame.grid(row=1, column=0, sticky="nsew")
        self.scrollable_frame.grid_columnconfigure(0, weight=1)
        self.back_button = ctk.CTkButton(self, text="Back to Quizzes", command=lambda: self.controller.show_frame("MainMenuFrame"), font=controller.FONTS["button"])
        self.back_button.grid(row=2, column=0, pady=20, sticky="e")
    
    def on_show(self, user_answers):
        for widget in self.scrollable_frame.winfo_children(): widget.destroy()
        for i, data in enumerate(user_answers):
            is_correct = data["user_answer"] == data["correct_answer"]
            card = ctk.CTkFrame(self.scrollable_frame, border_width=2, border_color="gray20")
            card.grid(row=i, column=0, padx=10, pady=10, sticky="ew")
            card.grid_columnconfigure(0, weight=1)
            q_label = ctk.CTkLabel(card, text=f"{i+1}. {data['question']}", font=self.controller.FONTS["h2"], wraplength=600, justify="left")
            q_label.grid(row=0, column=0, padx=20, pady=(20,10), sticky="w")
            user_color = ("#2ECC71", "#27AE60") if is_correct else ("#E74C3C", "#C03B2B")
            user_answer_label = ctk.CTkLabel(card, text=f"Your answer: {data['user_answer']}", text_color=user_color, font=self.controller.FONTS["body"], wraplength=600, justify="left")
            user_answer_label.grid(row=1, column=0, padx=20, pady=10, sticky="w")
            if not is_correct:
                correct_answer_label = ctk.CTkLabel(card, text=f"Correct answer: {data['correct_answer']}", font=self.controller.FONTS["body"], wraplength=600, justify="left")
                correct_answer_label.grid(row=2, column=0, padx=20, pady=(0,20), sticky="w")
    def setup_keyboard_nav(self): self.back_button.focus_set()

class HistoryFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.grid_columnconfigure(0, weight=1); self.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(self, text="Quiz History", font=controller.FONTS["h1"]).grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.scrollable_frame = ctk.CTkScrollableFrame(self)
        self.scrollable_frame.grid(row=1, column=0, sticky="nsew")
        self.scrollable_frame.grid_columnconfigure(0, weight=1)

    def on_show(self, **kwargs):
        for widget in self.scrollable_frame.winfo_children(): widget.destroy()
        history = load_history()
        if not history:
            ctk.CTkLabel(self.scrollable_frame, text="No quiz history yet.", font=self.controller.FONTS["body"]).pack(pady=20)
            return
        
        for i, record in enumerate(reversed(history)): # Show newest first
            card = ctk.CTkFrame(self.scrollable_frame, border_width=2, border_color="gray20")
            card.grid(row=i, column=0, padx=10, pady=10, sticky="ew")
            card.grid_columnconfigure(1, weight=1)
            
            title_label = ctk.CTkLabel(card, text=record["quiz_title"], font=self.controller.FONTS["h2"])
            title_label.grid(row=0, column=0, columnspan=2, padx=20, pady=(20, 10), sticky="w")
            
            score_label = ctk.CTkLabel(card, text=f"Score: {record['score']} / {record['total']}", font=self.controller.FONTS["body"])
            score_label.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")
            
            date_label = ctk.CTkLabel(card, text=record["timestamp"], font=self.controller.FONTS["body"], text_color="gray")
            date_label.grid(row=1, column=1, padx=20, pady=(0, 20), sticky="e")
    
    def setup_keyboard_nav(self): self.focus_set()

class BulkAddFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.grid_columnconfigure(0, weight=1); self.grid_rowconfigure(0, weight=1)
        self.card = ctk.CTkFrame(self); self.card.grid(row=0, column=0, sticky="nsew", pady=10)
        self.card.grid_columnconfigure(0, weight=1); self.card.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(self.card, text="Bulk Add Questions", font=controller.FONTS["h1"]).grid(row=0, column=0, padx=20, pady=20, sticky="w")
        self.quiz_title_entry = ctk.CTkEntry(self.card, placeholder_text="Enter New or Existing Quiz Title", font=controller.FONTS["body"], height=40)
        self.quiz_title_entry.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.textbox = ctk.CTkTextbox(self.card, height=300, font=("Consolas", 16))
        self.textbox.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")
        self.button_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.button_frame.grid(row=3, column=0, padx=20, pady=20, sticky="e")
        self.add_button = ctk.CTkButton(self.button_frame, text="Add Questions", command=self.parse_and_add, font=controller.FONTS["button"])
        self.add_button.pack()
        self.status_label = ctk.CTkLabel(self, text="", font=controller.FONTS["body"])
        self.status_label.grid(row=1, column=0, padx=20, pady=10, sticky="w")

    def on_show(self, **kwargs):
        self.textbox.delete("1.0", "end"); self.textbox.insert("0.0", "Paste questions here.\n\nExample:\nWhat is 2+2?\n- 3\n* 4\n- 5")
        self.status_label.configure(text="")
        
    def setup_keyboard_nav(self): self.quiz_title_entry.focus_set()
    def parse_and_add(self):
        text, quiz_title = self.textbox.get("1.0", "end-1c").strip(), self.quiz_title_entry.get().strip()
        if not quiz_title: self.status_label.configure(text="Quiz title is required.", text_color="orange"); return
        new_questions = []
        try:
            for block in text.split("\n\n"):
                if not block.strip(): continue
                lines = [line.strip() for line in block.strip().split("\n") if line.strip()]
                if len(lines) < 2: continue
                q_text, options, answer = lines[0], [], None
                for line in lines[1:]:
                    option_text = re.sub(r'^[*-]\s*', '', line)
                    options.append(option_text)
                    if line.startswith("*"): answer = option_text
                if not all([q_text, options, answer]): raise ValueError(f"Malformed block near: '{block[:30]}...'")
                new_questions.append({"question": q_text, "options": options, "answer": answer})
            self.controller.add_new_questions(quiz_title, new_questions)
            self.status_label.configure(text=f"Added {len(new_questions)} questions to '{quiz_title}'!", text_color="green")
            self.textbox.delete("1.0", "end")
        except Exception as e:
            self.status_label.configure(text=f"Error: {e}", text_color="red")

if __name__ == "__main__":
    app = QuizApp()
    app.mainloop()

