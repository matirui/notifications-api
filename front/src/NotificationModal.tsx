import {type SubmitEvent, useState} from "react";
import {
    type Channel, createNotification, type Notification, type NotificationCreate, updateNotification
} from "./api.ts";

type Props = {
    // Si viene, el modal edita esa notificación; si no, crea una nueva
    notification?: Notification;
    onClose: () => void;
    onSaved: () => void;
};

// Home la monta solo mientras está abierta: cada apertura arranca con el estado limpio
export default function NotificationModal({notification, onClose, onSaved}: Props) {
    const editing = notification !== undefined;
    const initial = (field: string) => String(notification?.payload[field] ?? "");
    const [channel, setChannel] = useState<Channel>(notification?.channel ?? "email");
    const [smsText, setSmsText] = useState(initial("text"));
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    // showModal() del <dialog> nativo da el backdrop y el cierre con Esc
    function openOnMount(dialog: HTMLDialogElement | null) {
        if (dialog && !dialog.open) dialog.showModal();
    }

    function buildBody(form: FormData): NotificationCreate {
        const recipient = String(form.get("recipient"));
        switch (channel) {
            case "email":
                return {
                    channel,
                    recipient,
                    payload: {
                        subject: String(form.get("subject")),
                        plain_text: String(form.get("plain_text")),
                    },
                };
            case "sms":
                return {channel, recipient, payload: {text: smsText}};
            case "push": {
                const url = String(form.get("url") || "");
                // Sin recipient: el backend manda a todas las suscripciones del usuario logueado
                return {
                    channel,
                    payload: {
                        title: String(form.get("title")),
                        body: String(form.get("body")),
                        // Al editar, un link vacío se manda como null para borrarlo
                        ...(url ? {url} : editing && {url: null}),
                    },
                };
            }
        }
    }

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        setError("");
        setLoading(true);
        try {
            const body = buildBody(new FormData(e.target));
            await (editing ? updateNotification(notification.id, body) : createNotification(body));
            onSaved();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    }

    return (
        <dialog ref={openOnMount} className="modal" onClose={onClose}>
            <div className="modal-box">
                <h2 className="text-lg font-bold mb-2">
                    {editing ? `Edit notification #${notification.id}` : "New notification"}
                </h2>

                <div role="alert" className={`alert alert-error alert-soft ${error ? "" : "hidden"}`}>
                    <span>{error}</span>
                </div>

                <form onSubmit={handleSubmit}>
                    <fieldset className="fieldset">
                        <label className="label" htmlFor="channel">Channel</label>
                        <select
                            id="channel"
                            className="select w-full"
                            value={channel}
                            disabled={editing}
                            onChange={(e) => setChannel(e.target.value as Channel)}
                        >
                            <option value="email">Email</option>
                            <option value="sms">SMS</option>
                            <option value="push">Push</option>
                        </select>

                        {channel !== "push" && (
                            <>
                                <label className="label" htmlFor="recipient">Recipient</label>
                                <input
                                    id="recipient"
                                    name="recipient"
                                    type={channel === "email" ? "email" : "tel"}
                                    className="input validator w-full"
                                    placeholder={channel === "email" ? "someone@example.com" : "+5491112345678"}
                                    defaultValue={notification?.recipient ?? ""}
                                    required
                                />
                            </>
                        )}

                        {channel === "email" && (
                            <>
                                <label className="label" htmlFor="subject">Subject</label>
                                <input id="subject" name="subject" className="input w-full"
                                       defaultValue={initial("subject")} required/>

                                <label className="label" htmlFor="plain_text">Message</label>
                                <textarea id="plain_text" name="plain_text" className="textarea w-full"
                                          defaultValue={initial("plain_text")} required/>
                            </>
                        )}

                        {channel === "sms" && (
                            <>
                                <label className="label" htmlFor="text">Message</label>
                                <textarea
                                    id="text"
                                    className="textarea w-full"
                                    maxLength={160}
                                    value={smsText}
                                    onChange={(e) => setSmsText(e.target.value)}
                                    required
                                />
                                <p className="label justify-end">{smsText.length}/160</p>
                            </>
                        )}

                        {channel === "push" && (
                            <>
                                <label className="label" htmlFor="title">Title</label>
                                <input id="title" name="title" className="input w-full"
                                       defaultValue={initial("title")} required/>

                                <label className="label" htmlFor="body">Message</label>
                                <textarea id="body" name="body" className="textarea w-full"
                                          defaultValue={initial("body")} required/>

                                <label className="label" htmlFor="url">Link (optional)</label>
                                <input
                                    id="url"
                                    name="url"
                                    type="url"
                                    className="input validator w-full"
                                    placeholder="https://..."
                                    defaultValue={initial("url")}
                                />
                                <p className="label">Sent to every device where you enabled notifications.</p>
                            </>
                        )}
                    </fieldset>

                    <div className="modal-action">
                        <button type="button" className="btn" onClick={onClose}>
                            Cancel
                        </button>
                        <button type="submit" className="btn btn-primary" disabled={loading}>
                            {loading && <span className="loading loading-spinner"></span>}
                            {editing ? "Save" : "Create"}
                        </button>
                    </div>
                </form>
            </div>
            <form method="dialog" className="modal-backdrop">
                <button>close</button>
            </form>
        </dialog>
    );
}
