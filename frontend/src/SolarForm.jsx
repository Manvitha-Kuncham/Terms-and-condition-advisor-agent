export default function SolarForm({ fields, onSubmit }) {
  const initial = Object.fromEntries(fields.map((f) => [f.id, ""]));
  const [values, setValues] = useState(initial);

  function handleChange(id, value) {
    setValues((v) => ({ ...v, [id]: value }));
  }

  function handleSubmit(e) {
    e.preventDefault();
    onSubmit(values);
  }

  const allFilled = fields.every((f) => !f.required || values[f.id] !== "");

  return (
    <form className="solar-form" onSubmit={handleSubmit}>
      <p className="form-title">Fill out the details below for your evaluation:</p>
      {fields.map((field) => (
        <div key={field.id} className="form-field">
          <label>{field.label}</label>
          {field.type === "text" && (
            <input
              type="text"
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              placeholder="Enter address..."
              required={field.required}
            />
          )}
          {field.type === "number" && (
            <input
              type="number"
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              required={field.required}
            />
          )}
          {field.type === "select" && (
            <select
              value={values[field.id]}
              onChange={(e) => handleChange(field.id, e.target.value)}
              required={field.required}
            >
              <option value="">Select...</option>
              {field.options.map((o) => <option key={o} value={o}>{o}</option>)}
            </select>
          )}
          {field.type === "yesno" && (
            <div className="yesno">
              {["Yes", "No"].map((opt) => (
                <button
                  key={opt}
                  type="button"
                  className={values[field.id] === opt ? "selected" : ""}
                  onClick={() => handleChange(field.id, opt)}
                >
                  {opt}
                </button>
              ))}
            </div>
          )}
        </div>
      ))}
      <button type="submit" disabled={!allFilled}>Submit for Evaluation</button>
    </form>
  );
}