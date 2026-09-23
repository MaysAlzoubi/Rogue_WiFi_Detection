# login/logic.py

class LoginController:
    def __init__(self):
        self.default_user = "admin"
        self.default_pass = "admin123"

    def authenticate(self, username, password):
        if not username or not password:
            return False, "الرجاء إدخال اسم المستخدم وكلمة المرور."
        if username == self.default_user and password == self.default_pass:
            return True, "تم تسجيل الدخول بنجاح."
        return False, "اسم المستخدم أو كلمة المرور غير صحيحة."