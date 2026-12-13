import {type SubmitEvent, useState} from "react";
import {type Channel, createNotification, type NotificationCreate} from "./api.ts";

type Props = {
    onClose: () => void;
    onCreated: () => void;
};

// Home la monta solo mientras está abierta: cada apertura arranca con el estado limpio
export default function NewNotificationModal({onClose, onCreated}: Props) {
    const [channel, setChannel] = useState<Channel>("email");
    const [smsText, setSmsText] = useState("");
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
                let data: Record<string, unknown>;
                try {
                    data = JSON.parse(String(form.get("data") || "{}"));
                } catch {
                    throw new Error("Data must be valid JSON");
                }
                return {
                    channel,
                    recipient,
                    payload: {device_id: String(form.get("device_id")), data},
                };
            }
        }
    }

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        setError("");
        setLoading(true);
        try {
            await createNotification(buildBody(new FormData(e.target)));
            onCreated();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    }

    return (
        <dialog ref={openOnMount} className="modal" onClose={onClose}>
            <div className="modal-box">
                <h2 className="text-lg font-bold mb-2">New notification</h2>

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
                            onChange={(e) => setChannel(e.target.value as Channel)}
                        >
                            <option value="email">Email</option>
                            <option value="sms">SMS</option>
                            <option value="push">Push</option>
                        </select>

                        <label className="label" htmlFor="recipient">Recipient</label>
                        <input
                            id="recipient"
                            name="recipient"
                            type={channel === "email" ? "email" : channel === "sms" ? "tel" : "text"}
                            className="input validator w-full"
                            placeholder={
                                channel === "email" ? "someone@example.com"
                                    : channel === "sms" ? "+5491112345678"
                                        : "Push subscription"
                            }
                            required
                        />

                        {channel === "email" && (
                            <>
                                <label className="label" htmlFor="subject">Subject</label>
                                <input id="subject" name="subject" className="input w-full" required/>

                                <label className="label" htmlFor="plain_text">Message</label>
                                <textarea id="plain_text" name="plain_text" className="textarea w-full" required/>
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
                                <label className="label" htmlFor="device_id">Device ID</label>
                                <input id="device_id" name="device_id" className="input w-full" required/>

                                <label className="label" htmlFor="data">Data (JSON)</label>
                                <textarea
                                    id="data"
                                    name="data"
                                    className="textarea w-full font-mono"
                                    placeholder='{"title": "Hi", "body": "..."}'
                                />
                            </>
                        )}
                    </fieldset>

                    <div className="modal-action">
                        <button type="button" className="btn" onClick={onClose}>
                            Cancel
                        </button>
                        <button type="submit" className="btn btn-primary" disabled={loading}>
                            {loading && <span className="loading loading-spinner"></span>}
                            Create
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
