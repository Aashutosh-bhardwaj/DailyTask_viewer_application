
import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiService {
  static const String baseUrl =
      "https://task-viewer-api.onrender.com";

  // FORGOT PASSWORD API
  static Future<String> forgotPassword({
    required String email,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/forgot-password"),
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
      },
      body: jsonEncode({
        "email": email.trim(),
      }),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode == 200) {
      return data["message"];
    }

    throw Exception(data["detail"] ?? "OTP request failed");
  }

  // VERIFY OTP API
  static Future<String> verifyResetOtp({
    required String email,
    required String otp,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/verify-reset-otp"),
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
      },
      body: jsonEncode({
        "email": email.trim(),
        "otp": otp.trim(),
      }),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode == 200) {
      return data["reset_token"];
    }

    throw Exception(data["detail"] ?? "OTP verification failed");
  }

  // RESET PASSWORD API
  static Future<String> resetPassword({
    required String resetToken,
    required String newPassword,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/reset-password"),
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer $resetToken",
      },
      body: jsonEncode({
        "new_password": newPassword,
      }),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode == 200) {
      return data["message"];
    }

    throw Exception(data["detail"] ?? "Password reset failed");
  }

  // SIGNUP API
  static Future<Map<String, dynamic>> signup(
      String email,
      String password,
      ) async {
    final response = await http.post(
      Uri.parse("$baseUrl/signup"),
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
      },
      body: jsonEncode({
        "email": email.trim(),
        "password": password,
      }),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode == 200) {
      return Map<String, dynamic>.from(data);
    }

    throw Exception(data["detail"] ?? "Signup failed");
  }

  // LOGIN API
  static Future<Map<String, dynamic>> login(
      String email,
      String password,
      ) async {
    try {
      final response = await http.post(
        Uri.parse("$baseUrl/login"),
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: jsonEncode({
          "email": email.trim(),
          "password": password,
        }),
      );

      final data = jsonDecode(response.body);

      if (response.statusCode == 200) {
        return Map<String, dynamic>.from(data);
      }

      throw Exception(data["detail"] ?? "Login failed");
    } catch (e) {
      print("LOGIN ERROR: $e");
      rethrow;
    }
  }

  // REGISTER FCM DEVICE TOKEN
  static Future<void> registerDevice({
    required String token,
    required String fcmToken,
  }) async {
    try {
      final response = await http.post(
        Uri.parse("$baseUrl/register-device"),
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "Authorization": "Bearer $token",
        },
        body: jsonEncode({
          "fcm_token": fcmToken,
        }),
      );

      final data = jsonDecode(response.body);

      if (response.statusCode == 200) {
        print("FCM DEVICE REGISTERED SUCCESSFULLY");
        return;
      }

      throw Exception(
        data["detail"] ?? "Device registration failed",
      );
    } catch (e) {
      print("FCM REGISTRATION ERROR: $e");
      rethrow;
    }
  }

  // ADD TASK API
  static Future<void> addTask({
    required String title,
    required String description,
    required DateTime dueDate,
    required String priority,
    required String token,
  }) async {
    try {
      final response = await http.post(
        Uri.parse("$baseUrl/tasks"),
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "Authorization": "Bearer $token",
        },
        body: jsonEncode({
          "title": title,
          "description": description,
          "due_date": dueDate.toIso8601String().split('T')[0],
          "priority": priority,
        }),
      );

      final data = jsonDecode(response.body);

      if (response.statusCode == 200) {
        print("TASK SAVED SUCCESSFULLY");
        print(response.body);
        return;
      }

      throw Exception(data["detail"] ?? "Task save failed");
    } catch (e) {
      print("ADD TASK ERROR: $e");
      rethrow;
    }
  }

  // GET TASKS API
  static Future<List<Map<String, dynamic>>> getTasks(
      String token,
      ) async {
    try {
      final response = await http.get(
        Uri.parse("$baseUrl/tasks"),
        headers: {
          "Accept": "application/json",
          "Authorization": "Bearer $token",
        },
      );

      final data = jsonDecode(response.body);

      if (response.statusCode == 200) {
        return List<Map<String, dynamic>>.from(data);
      }

      throw Exception(data["detail"] ?? "Could not load tasks");
    } catch (e) {
      print("GET TASKS ERROR: $e");
      rethrow;
    }
  }
}
