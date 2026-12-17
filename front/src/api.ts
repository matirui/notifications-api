import {getToken} from "./auth.ts";

export type Channel = "email" | "sms" | "push";
export type Status = "pending" | "delivered" | "failed";

export type Notification = {
    id: number;
    user_id: number;
    channel: Channel;
    recipient: string | null;
    status: Status;
    date_created: string;
    date_sent: string | null;
    last_error: string | null;
    payload: Record<string, unknown>;
};

export type NotificationCreate =
    | { channel: "email"; recipient: string; payload: { subject: string; plain_text: string } }
    | { channel: "sms"; recipient: string; payload: { text: string } }
    | { channel: "push"; payload: { title: string; body: string; url?: string | null } };

export class UnauthorizedError extends Error {
}

async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
    const token = getToken();
    const res = await fetch(url, {
        ...init,
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
            ...init.headers,
        },
    });

    // La sesión la cierra quien llama (logout en Home)
    if (res.status === 401) {
        throw new UnauthorizedError("Session expired");
    }
    if (!res.ok) {
        throw new Error(await errorMessage(res));
    }
    return res.json();
}

// FastAPI devuelve {detail: string} o, en un 422, {detail: [{loc, msg}, ...]}
async function errorMessage(res: Response): Promise<string> {
    const text = await res.text();
    try {
        const {detail} = JSON.parse(text);
        if (typeof detail === "string") return detail;
        if (Array.isArray(detail)) {
            return detail.map((d) => `${d.loc?.slice(1).join(".")}: ${d.msg}`).join(" · ");
        }
    } catch {
        // la respuesta no era JSON
    }
    return text || `Error ${res.status}`;
}

export function getNotifications() {
    return request<Notification[]>("/api/v1/notifications");
}

export function createNotification(body: NotificationCreate) {
    return request<Notification>("/api/v1/notifications", {method: "POST", body: JSON.stringify(body)});
}

// El PATCH acepta el mismo body que el POST: se mandan todos los campos del formulario
export function updateNotification(id: number, body: NotificationCreate) {
    return request<Notification>(`/api/v1/notifications/${id}`, {method: "PATCH", body: JSON.stringify(body)});
}

export function retryNotification(id: number) {
    return request<Notification>(`/api/v1/notifications/${id}/retry`, {method: "POST"});
}

export function getVapidPublicKey() {
    return request<{ key: string }>("/api/v1/notifications/vapid-public-key")
}

export function subscribeToPushNotifications(subscription: PushSubscription) {
    return request("/api/v1/notifications/subscribe-to-push", {
        method: "POST",
        body: JSON.stringify(subscription)
    });
}

// Endpoints públicos: sin token, y un 401 acá es un error de negocio (token de reset inválido), no sesión vencida
async function publicPost<T>(url: string, body: unknown): Promise<T> {
    const res = await fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body),
    });
    if (!res.ok) {
        throw new Error(await errorMessage(res));
    }
    return res.json();
}

type Message = { message: string };

export function registerUser(body: { username: string; email: string; password: string }) {
    return publicPost<{ id: number; username: string; email: string }>("/api/v1/users", body);
}

export function forgotPassword(email: string) {
    return publicPost<Message>("/api/v1/users/forgot-password", {email});
}

export function resetPassword(token: string, new_password: string) {
    return publicPost<Message>("/api/v1/users/reset-password", {token, new_password});
}
