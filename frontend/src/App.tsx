import { AppShell } from "./app/AppShell";
import { SettingsProvider } from "./settings/SettingsContext";

export default function App() {
  return (
    <SettingsProvider>
      <AppShell />
    </SettingsProvider>
  );
}
