import {type SubmitEvent, useState} from "react";
import {Link, useNavigate} from "react-router";
import {registerUser} from "./api.ts";

export default function Register() {
    const navigate = useNavigate();
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        const form = new FormData(e.target);
        const password = String(form.get("password"));

        if (password !== form.get("confirm")) {
            setError("Passwords don't match");
            return;
        }

        setError("");
        setLoading(true);
        try {
            await registerUser({
                username: String(form.get("username")),
                email: String(form.get("email")),
                password,
            });
            navigate("/login", {state: {notice: "Account created. You can sign in now."}});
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
                    <h1 className="card-title text-2xl justify-center mb-2">Create account</h1>

                    {error && (
                        <div role="alert" className="alert alert-error alert-soft">
                            <span>{error}</span>
                        </div>
                    )}

                    <fieldset className="fieldset">
                        <label className="label" htmlFor="username">Username</label>
                        <input id="username" name="username" className="input validator w-full"
                               minLength={3} maxLength={50} required/>
                        <p className="validator-hint hidden">Between 3 and 50 characters</p>

                        <label className="label" htmlFor="email">Email</label>
                        <input id="email" name="email" type="email" className="input validator w-full"
                               placeholder="you@example.com" maxLength={120} required/>
                        <p className="validator-hint hidden">Enter a valid email address</p>

                        <label className="label" htmlFor="password">Password</label>
                        <input id="password" name="password" type="password" className="input validator w-full"
                               minLength={8} autoComplete="new-password" required/>
                        <p className="validator-hint hidden">At least 8 characters</p>

                        <label className="label" htmlFor="confirm">Confirm password</label>
                        <input id="confirm" name="confirm" type="password" className="input w-full"
                               autoComplete="new-password" required/>
                    </fieldset>

                    <button className="btn btn-primary w-full mt-4" disabled={loading}>
                        {loading && <span className="loading loading-spinner"></span>}
                        Create account
                    </button>

                    <p className="text-sm text-center mt-2">
                        Already have an account? <Link to="/login" className="link">Sign in</Link>
                    </p>
                </form>
            </div>
        </div>
    );
}
