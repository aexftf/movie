// Legacy chat timestamps are stored in the server's UTC timezone without a suffix.
export function chatTime(value:string):string {
  if(!value)return ''
  const raw=/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(value)?value.replace(' ','T')+'Z':value
  const date=new Date(raw)
  if(!Number.isFinite(date.getTime()))return value
  return new Date(date.getTime()+8*3600000).toISOString().slice(0,19).replace('T',' ')
}
