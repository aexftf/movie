export function chatImage(text:string){return /^\[图片\](\/uploads\/images\/chat-[a-f0-9]{32}\.(?:png|jpg))$/.exec(text||'')?.[1]||''}
export function previewChatImage(text:string){const url=chatImage(text);if(url)uni.previewImage({urls:[url],current:url})}
export function chatPreview(text:string){return chatImage(text)?'[图片]':text}
