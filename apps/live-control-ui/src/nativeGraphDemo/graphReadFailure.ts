import { NativeGraphDemoApiError } from "./nativeGraphDemoApi";

export function readFailure(error:unknown){
  if(error instanceof NativeGraphDemoApiError){
    if(error.status===401||error.status===403)return "access";
    if(error.code==="invalid_managed_world_response")return "refresh";
    if([502,503,504].includes(error.status))return "interrupted";
  }
  return error instanceof TypeError?"interrupted":"refresh";
}
