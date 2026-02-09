import { useCallback, useEffect, useState } from "react";
import NetInfo from "@react-native-community/netinfo";
import { syncPendingOps } from "@/services/sync";

export function useOfflineSync() {
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);
  const [pending, setPending] = useState(0);
  const [authError, setAuthError] = useState<string | null>(null);

  const runSync = useCallback(async () => {
    const result = await syncPendingOps();
    if (result.synced > 0) setLastSyncAt(new Date().toISOString());
    setPending(result.pending);
    setAuthError(result.authError ?? null);
  }, []);

  useEffect(() => {
    runSync();
    const unsubscribe = NetInfo.addEventListener(() => {
      runSync();
    });
    return () => unsubscribe();
  }, [runSync]);

  return { lastSyncAt, pending, authError, runSync };
}
