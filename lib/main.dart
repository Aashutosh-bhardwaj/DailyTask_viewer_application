import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:pharmafly/Screens/splashscreen.dart';

import 'firebase_options.dart';

final FlutterLocalNotificationsPlugin localNotifications =
    FlutterLocalNotificationsPlugin();

const AndroidNotificationChannel taskViewerChannel =
    AndroidNotificationChannel(
      'task_viewer_channel',
      'Task Viewer Notifications',
      description: 'Notifications for newly added tasks',
      importance: Importance.high,
      playSound: true,
    );

@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(
  RemoteMessage message,
) async {
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );

  debugPrint('Background message: ${message.messageId}');
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );

  FirebaseMessaging.onBackgroundMessage(
    firebaseMessagingBackgroundHandler,
  );

  await initializeLocalNotifications();
  await requestNotificationPermission();
  await registerFirebaseMessaging();

  FirebaseMessaging.onMessage.listen((RemoteMessage message) async {
    debugPrint('Foreground message: ${message.messageId}');

    final RemoteNotification? notification = message.notification;
    if (notification == null) return;

    await localNotifications.show(
      id: notification.hashCode,
      title: notification.title ?? 'Task Viewer',
      body: notification.body ?? 'You have a new task',
      notificationDetails: const NotificationDetails(
        android: AndroidNotificationDetails(
          'task_viewer_channel',
          'Task Viewer Notifications',
          channelDescription: 'Notifications for newly added tasks',
          importance: Importance.max,
          priority: Priority.high,
          playSound: true,
          icon: '@mipmap/ic_launcher',
        ),
      ),
    );
  });

  FirebaseMessaging.onMessageOpenedApp.listen((RemoteMessage message) {
    debugPrint('Notification opened app: ${message.messageId}');
  });

  final RemoteMessage? initialMessage =
      await FirebaseMessaging.instance.getInitialMessage();

  if (initialMessage != null) {
    debugPrint('App started by notification: ${initialMessage.messageId}');
  }

  runApp(const MyApp());
}

Future<void> initializeLocalNotifications() async {
  const AndroidInitializationSettings androidSettings =
      AndroidInitializationSettings('@mipmap/ic_launcher');

  const DarwinInitializationSettings iosSettings =
      DarwinInitializationSettings();

  const InitializationSettings initializationSettings =
      InitializationSettings(
        android: androidSettings,
        iOS: iosSettings,
        macOS: iosSettings,
      );

  await localNotifications.initialize(
    settings: initializationSettings,
  );

  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    await localNotifications
        .resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin
        >()
        ?.createNotificationChannel(taskViewerChannel);
  }
}

Future<void> requestNotificationPermission() async {
  final FirebaseMessaging messaging = FirebaseMessaging.instance;

  final NotificationSettings settings = await messaging.requestPermission(
    alert: true,
    announcement: false,
    badge: true,
    carPlay: false,
    criticalAlert: false,
    provisional: false,
    sound: true,
  );

  debugPrint('Notification permission: ${settings.authorizationStatus}');

  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    await localNotifications
        .resolvePlatformSpecificImplementation<
          AndroidFlutterLocalNotificationsPlugin
        >()
        ?.requestNotificationsPermission();
  }
}

Future<void> registerFirebaseMessaging() async {
  try {
    final FirebaseMessaging messaging = FirebaseMessaging.instance;

    messaging.onRegistered.listen((registrationId) {
      debugPrint('Firebase Messaging registered: $registrationId');
    });

    await messaging.register();
  } catch (error) {
    debugPrint('Firebase Messaging registration error: $error');
  }
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Task Viewer',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: Colors.deepPurple,
        ),
        useMaterial3: true,
      ),
      home: const SplashScreen(),
    );
  }
}