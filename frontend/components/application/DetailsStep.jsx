'use client'

import { Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Panel } from '@/components/shared'
import { cn } from '@/lib/utils'
import { FORM_SECTIONS } from './fields'

function Field({ field, value, error, fresh, onChange }) {
  const id = `field-${field.key}`
  const note = error || (fresh ? 'Filled for you. Please check it.' : field.hint)
  const props = {
    id,
    name: field.key,
    value: value ?? '',
    onChange: (e) => onChange(field.key, e.target.value),
    'aria-invalid': !!error,
    'aria-required': field.required,
    'aria-describedby': note ? `${id}-note` : undefined,
  }
  const look = cn('text-base sm:text-sm', error && 'border-destructive', fresh && !error && 'border-primary bg-primary/5')

  return (
    <div className={cn('space-y-1.5', field.wide && 'sm:col-span-2')}>
      <label htmlFor={id} className="font-medium">
        {field.label}{!field.required && <span className="font-normal text-muted-foreground"> (optional)</span>}
      </label>
      {field.type === 'select' ? (
        <select {...props} className={cn('h-11 w-full rounded-lg border border-input bg-background px-3', look)}>
          <option value="">Choose</option>
          {field.options.map((o) => <option key={o}>{o}</option>)}
          {value && !field.options.includes(value) && <option>{value}</option>}
        </select>
      ) : field.type === 'textarea' ? (
        <Textarea {...props} rows={4} maxLength={field.maxLength} className={look} />
      ) : (
        <Input {...props} type={field.type} inputMode={field.inputMode} autoComplete={field.autoComplete} className={cn('h-11', look)} />
      )}
      {note && <p id={`${id}-note`} className={cn('text-sm', error ? 'text-destructive' : 'text-muted-foreground')}>{note}</p>}
    </div>
  )
}

export default function DetailsStep({ form, errors, fresh, dirty, saving, onChange, onSave, onBack }) {
  return (
    <form noValidate onSubmit={(e) => { e.preventDefault(); onSave() }} className="space-y-6">
      {FORM_SECTIONS.map((section) => (
        <Panel key={section.title} title={section.title}>
          <div className="grid gap-5 sm:grid-cols-2">
            {section.fields.map((field) => (
              <Field
                key={field.key}
                field={field}
                value={form[field.key]}
                error={errors[field.key]}
                fresh={fresh.has(field.key)}
                onChange={onChange}
              />
            ))}
          </div>
        </Panel>
      ))}

      <div className="sticky bottom-0 z-10 -mx-4 flex flex-wrap items-center justify-end gap-3 border-t border-border bg-background px-4 py-3 sm:mx-0 sm:px-0">
        <p role="status" className="mr-auto text-muted-foreground">{dirty ? 'You have changes that are not saved.' : 'All changes saved.'}</p>
        <Button type="button" variant="ghost" className="hidden h-11 sm:inline-flex" onClick={onBack}>Back to documents</Button>
        <Button type="submit" size="lg" disabled={saving || !dirty}>
          {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Save application
        </Button>
      </div>
    </form>
  )
}
