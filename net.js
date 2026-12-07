export async function request(url, body){
  const response = await fetch(url, {
    cache:'no-store', signal:AbortSignal.timeout(4500),
    ...(body === undefined ? {} : {
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
    })
  });
  const value = await response.json();
  if(!response.ok)throw Object.assign(new Error(value.error || '请求失败'),{status:response.status});
  return value;
}

