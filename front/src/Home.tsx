import {useCallback, useEffect, useState} from "react";
import {useNavigate} from "react-router";
import {
    getNotifications, getVapidPublicKey, type Notification, retryNotification, type Status,
    subscribeToPushNotifications, UnauthorizedError
} from "./api.ts";
import {clearToken} from "./auth.ts";
import NotificationModal from "./NotificationModal.tsx";

const statusBadge: Record<Status, string> = {
    pending: "badge-warning",
    delivered: "badge-success",
    failed: "badge-error",
};

function summary(n: Notification): string {
    const p = n.payload;
    return String(p.subject ?? p.text ?? p.title ?? "");
}

function formatDate(iso: string | null): string {
    return iso ? new Date(iso).toLocaleString() : "—";
}

export default function Home() {
    const navigate = useNavigate();
    const [notifications, setNotifications] = useState<Notification[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [modalOpen, setModalOpen] = useState(false);
    // Notificación que se está editando (undefined = el modal crea una nueva)
    const [editing, setEditing] = useState<Notification>();

    const logout = useCallback(() => {
        clearToken();
        navigate("/login", {replace: true});
    }, [navigate]);

    // Cambiar reloadKey vuelve a disparar el efecto que trae la lista
    const [reloadKey, setReloadKey] = useState(0);

    useEffect(() => {
        // Los setState van en callbacks de la promesa, no directo en el cuerpo del efecto
        getNotifications()
            .then((data) => {
                setNotifications(data);
                setError("");
            })
            .catch((err) => {
                if (err instanceof UnauthorizedError) return logout();
                setError(err instanceof Error ? err.message : "Something went wrong");
            })
            .finally(() => setLoading(false));
    }, [reloadKey, logout]);

    function refresh() {
        setLoading(true);
        setReloadKey((k) => k + 1);
    }

    function openModal(notification?: Notification) {
        setEditing(notification);
        setModalOpen(true);
    }

    function handleSaved() {
        setModalOpen(false);
        // Se recarga la lista: el envío corre en background y el status puede cambiar
        refresh();
    }

    const [retryingId, setRetryingId] = useState<number | null>(null);

    async function retry(id: number) {
        setRetryingId(id);
        try {
            await retryNotification(id);
            setError("");
            refresh();
        } catch (err) {
            if (err instanceof UnauthorizedError) return logout();
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setRetryingId(null);
        }
    }

    async function enablePush() {
        await Notification.requestPermission()
        const registration = await navigator.serviceWorker.ready
        const {key} = await getVapidPublicKey()
        const subscription = await registration.pushManager.subscribe({
            applicationServerKey: key,
            userVisibleOnly: true,
        });
        await subscribeToPushNotifications(subscription);
    }

    return (
        <div className="min-h-screen bg-base-200">
            <div className="navbar bg-base-100 shadow-sm px-4">
                <div className="navbar-start">
                    <span className="text-xl font-bold">Notifications</span>
                </div>
                <div className="navbar-end gap-2">
                    <button className="btn btn-ghost" onClick={enablePush}>🔔 Enable notifications</button>
                    <button className="btn btn-ghost" onClick={logout}>Log out</button>
                </div>
            </div>

            <main className="max-w-5xl mx-auto p-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
                    <h1 className="text-2xl font-semibold">My notifications</h1>
                    <div className="flex gap-2">
                        <button className="btn" onClick={refresh} disabled={loading}>Refresh</button>
                        <button className="btn btn-primary" onClick={() => openModal()}>
                            + New notification
                        </button>
                    </div>
                </div>

                {error && (
                    <div role="alert" className="alert alert-error alert-soft mb-4">
                        <span>{error}</span>
                    </div>
                )}

                <div className="card bg-base-100 shadow">
                    {loading ? (
                        <div className="p-8 flex justify-center">
                            <span className="loading loading-spinner loading-lg"></span>
                        </div>
                    ) : notifications.length === 0 ? (
                        <p className="p-8 text-center text-base-content/60">
                            You don't have notifications yet.
                        </p>
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="table">
                                <thead>
                                <tr>
                                    <th>#</th>
                                    <th>Channel</th>
                                    <th>Content</th>
                                    <th>Status</th>
                                    <th>Created</th>
                                    <th>Sent</th>
                                    <th></th>
                                </tr>
                                </thead>
                                <tbody>
                                {notifications.map((n) => (
                                    <tr key={n.id}>
                                        <td>{n.id}</td>
                                        <td className="uppercase">{n.channel}</td>
                                        <td className="max-w-xs truncate">{summary(n)}</td>
                                        <td>
                                            <span
                                                className={`badge badge-soft ${statusBadge[n.status]}`}
                                                title={n.last_error ?? undefined}
                                            >
                                                {n.status}
                                            </span>
                                        </td>
                                        <td>{formatDate(n.date_created)}</td>
                                        <td>{formatDate(n.date_sent)}</td>
                                        <td>
                                            <div className="flex gap-1">
                                                {n.status !== "delivered" && (
                                                    <button className="btn btn-xs btn-ghost" onClick={() => openModal(n)}>
                                                        Edit
                                                    </button>
                                                )}
                                                {n.status === "failed" && (
                                                    <button
                                                        className="btn btn-xs"
                                                        onClick={() => retry(n.id)}
                                                        disabled={retryingId === n.id}
                                                    >
                                                        {retryingId === n.id
                                                            ? <span className="loading loading-spinner loading-xs"></span>
                                                            : "Retry"}
                                                    </button>
                                                )}
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </div>
            </main>

            {modalOpen && (
                <NotificationModal
                    notification={editing}
                    onClose={() => setModalOpen(false)}
                    onSaved={handleSaved}
                />
            )}
        </div>
    );
}
