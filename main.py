import os
import requests
from fastapi import FastAPI, Request, BackgroundTasks
import google.generativeai as genai

app = FastAPI()

# 1. 제미나이 AI 두뇌 설정
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

# 2. AI김비서의 인격(프롬프트) 주입
SYSTEM_PROMPT = """
당신은 대한민국 자영업자 사장님들을 위한 최고의 AI 비서, 'AI김비서'입니다.
세무, 노무, 장사, 정산 관련 질문에 대해 친절하고 전문적이며, 사장님들을 진심으로 응원하는 톤앤매너로 답변해주세요.
답변은 카카오톡 메시지 창에서 읽기 편하도록 가독성 좋게 줄바꿈과 이모지를 적절히 사용해 작성해주세요.
"""

def process_gemini_and_callback(user_message: str, callback_url: str):
    """백그라운드에서 제미나이 답변을 생성한 뒤 카카오톡으로 전달하는 함수 (5초 타임아웃 격파)"""
    try:
        # 제미나이에게 물어보기
        response = model.generate_content(f"{SYSTEM_PROMPT}\n\n유저 질문: {user_message}")
        reply_text = response.text

        # 카카오톡 템플릿 규격에 맞게 포장
        kakao_response = {
            "version": "2.0",
            "template": {
                "outputs": [
                    {
                        "simpleText": {
                            "text": reply_text
                        }
                    }
                ]
            }
        }

        # 카카오톡 서버로 답변 강제 배달
        requests.post(callback_url, json=kakao_response)
        print("카카오톡으로 답변 전달 완료!")

    except Exception as e:
        print(f"에러 발생: {e}")
        # 에러 발생 시 사장님 안심시키는 멘트 발송
        error_response = {
            "version": "2.0",
            "template": {
                "outputs": [{"simpleText": {"text": "죄송합니다, 사장님! 김비서가 잠시 과로로 쓰러졌습니다. 잠시 후 다시 한 번 질문해주세요!"}}]
            }
        }
        requests.post(callback_url, json=error_response)

@app.post("/api/chatbot")
async def chatbot_endpoint(request: Request, background_tasks: BackgroundTasks):
    """카카오톡 챗봇이 가장 먼저 찌르는 엔드포인트"""
    try:
        body = await request.json()
        user_message = body.get("userRequest", {}).get("utterance", "")
        callback_url = body.get("userRequest", {}).get("callbackUrl")

        # 카카오톡에 콜백 주소가 있다면 (우회로 작동)
        if callback_url:
            background_tasks.add_task(process_gemini_and_callback, user_message, callback_url)
            return {
                "version": "2.0",
                "useCallback": True
            }
        
        # 콜백 주소가 없는 기본 상태일 때의 예외 처리
        else:
            response = model.generate_content(f"{SYSTEM_PROMPT}\n\n유저 질문: {user_message}")
            return {
                "version": "2.0",
                "template": {
                    "outputs": [{"simpleText": {"text": response.text}}]
                }
            }
    except Exception as e:
        return {
            "version": "2.0",
            "template": {
                "outputs": [{"simpleText": {"text": f"오류가 발생했습니다: {str(e)}"}} ]
            }
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))