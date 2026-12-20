import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { CreateServiceInput } from "../types/telemetry";

interface AddServiceModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (input: CreateServiceInput) => Promise<void>;
}

function toKebabSlug(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function AddServiceModal({
  open,
  onClose,
  onSubmit,
}: AddServiceModalProps) {
  const titleId = useId();
  const nameInputRef = useRef<HTMLInputElement>(null);

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [endpointUrl, setEndpointUrl] = useState("https://");
  const [category, setCategory] = useState("Core API");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    nameInputRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  const handleNameChange = (value: string) => {
    setName(value);
    if (!slugTouched) {
      setSlug(toKebabSlug(value));
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        slug: slug.trim(),
        endpoint_url: endpointUrl.trim(),
        category: category.trim(),
        description: description.trim(),
      });
      setName("");
      setSlug("");
      setSlugTouched(false);
      setEndpointUrl("https://");
      setCategory("Core API");
      setDescription("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add service");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="modal-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="modal-header">
          <h2 id={titleId}>Register monitored service</h2>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onClose}
            aria-label="Close modal"
          >
            Close
          </button>
        </div>

        {error && (
          <div className="form-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="service-name">Service name</label>
            <input
              ref={nameInputRef}
              id="service-name"
              type="text"
              required
              minLength={2}
              maxLength={80}
              value={name}
              onChange={(e) => handleNameChange(e.target.value)}
              placeholder="e.g. Payments Webhook API"
            />
          </div>

          <div className="form-field">
            <label htmlFor="service-slug">Slug (kebab-case)</label>
            <input
              id="service-slug"
              type="text"
              required
              pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$"
              value={slug}
              onChange={(e) => {
                setSlugTouched(true);
                setSlug(e.target.value);
              }}
              placeholder="payments-webhook-api"
            />
          </div>

          <div className="form-field">
            <label htmlFor="service-endpoint">Health check URL</label>
            <input
              id="service-endpoint"
              type="url"
              required
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              placeholder="https://api.example.org/health"
            />
          </div>

          <div className="form-field">
            <label htmlFor="service-category">Category</label>
            <select
              id="service-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="Core API">Core API</option>
              <option value="Edge & Delivery">Edge &amp; Delivery</option>
              <option value="Data & Events">Data &amp; Events</option>
              <option value="Web Frontend">Web Frontend</option>
              <option value="Compute">Compute</option>
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="service-description">Description</label>
            <textarea
              id="service-description"
              rows={2}
              maxLength={240}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short summary of what this service is responsible for."
            />
          </div>

          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
            >
              {submitting ? "Adding..." : "Add service"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
