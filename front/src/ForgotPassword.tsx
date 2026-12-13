import {type SubmitEvent, useState} from "react";
import {Link} from "react-router";
import {forgotPassword} from "./api.ts";

export default function ForgotPassword() {
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        const form = new FormData(e.target);
        setError("");
        setLoading(true);
        try {
            // El backend responde lo mismo exista o no el email, para no revelar cuentas
            const res = await forgotPassword(String(form.get("email")));
            setMessage(res.message);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="min-h-screen flex items-center justify-center bg-base-200 p-4">
            <div className="card w-full max-w-sm bg-base-100 shadow-xl">
                <form onSubmit={handleSubmit} className="card-body">
                    <h1 className="card-title text-2xl justify-center mb-2">Forgot password</h1>

                    {message ? (
                        <div role="alert" className="alert alert-success alert-soft">
                            <span>{message}</span>
                        </div>
                    ) : (
                        <>
                            <p className="text-sm text-base-content/70">
                                Enter your email and we'll send you a link to reset your password.
                            </p>

                            {error && (
                                <div role="alert" className="alert alert-error alert-soft">
                                    <span>{error}</span>
                                </div>
                            )}

                            <fieldset className="fieldset">
                                <label className="label" htmlFor="email">Email</label>
                                <input id="email" name="email" type="email" className="input validator w-full"
                                       placeholder="you@example.com" required/>
                                <p className="validator-hint hidden">Enter a valid email address</p>
                            </fieldset>

                            <button className="btn btn-primary w-full mt-4" disabled={loading}>
                                {loading && <span className="loading loading-spinner"></span>}
                                Send reset link
                            </button>
                        </>
                    )}

                    <p className="text-sm text-center mt-2">
                        <Link to="/login" className="link">Back to sign in</Link>
                    </p>
                </form>
            </div>
        </div>
    );
}
