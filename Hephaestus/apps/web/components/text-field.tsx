"use client";

import { forwardRef } from "react";

type Props = React.InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  supporting?: React.ReactNode;   // helper text under the field
  trailing?: React.ReactNode;     // e.g. a show-password icon button
  invalid?: boolean;
};

/** Material 3 outlined text field: the label sits in the field and floats onto the outline when focused or filled. */
const TextField = forwardRef<HTMLInputElement, Props>(function TextField(
  { label, supporting, trailing, invalid, id, className = "", ...input }, ref,
) {
  const fieldId = id ?? `f-${label.toLowerCase().replace(/\W+/g, "-")}`;
  const helpId = supporting ? `${fieldId}-help` : undefined;
  return (
    <div className={`md-field${invalid ? " md-field-invalid" : ""}${trailing ? " md-field-trailing" : ""} ${className}`}>
      <input id={fieldId} ref={ref} placeholder=" " aria-invalid={invalid || undefined} aria-describedby={helpId} {...input} />
      <label htmlFor={fieldId}>{label}</label>
      {trailing && <span className="md-field-trail">{trailing}</span>}
      {supporting && <small id={helpId} className="md-field-support">{supporting}</small>}
    </div>
  );
});

export default TextField;
