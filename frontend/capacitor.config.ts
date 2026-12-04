import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.yupiboard.app",
  appName: "YupiBoard",
  webDir: "dist",
  server: {
    androidScheme: "https",
    hostname: "yupiboard.localhost",
  },
  plugins: {
    Preferences: {
      group: "YupiBoardPreferences",
    },
    // No "alert": Android shows no banner while the app is open, where the notification bell
    // already updates over SSE.
    PushNotifications: { presentationOptions: [] },
    SocialLogin: {
      providers: { google: true, facebook: false, apple: false, twitter: false },
    },
  },
};

export default config;
