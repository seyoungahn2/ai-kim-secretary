import os
import requests
from fastapi import FastAPI, Request, BackgroundTasks
from google import genai
from google.genai import types
from google.genai.errors import APIError

app = FastAPI()

# 1. 구글 최신 표준 클라이언트 설정
client = genai.Client()
MODEL_NAME = 'gemini-2.0-flash'

# 2. AI김비서의 인격(프롬프트) 정의
SYSTEM_PROMPT = """
당신은 대한민국 자영업자 사장님들을 위한 최고의 AI 비서, 'AI김비서'입니다.
세무, 노무, 장사, 정산 관련 질문에 대해 친절하고 전문적이며, 사장님들을 진심으로 응원하는 톤앤매너로 답변해주세요.
답변은 카카오톡 메시지 창에서 읽기 편하도록 가독성 좋게 줄바꿈과 이모지를 적절히 사용해 작성해주세요.
"""

def process_gemini_and_callback(user_message: str, callback_url: str):
    """백그라운드에서 제미나이 답변을 생성한 뒤 카카오톡으로 전달하는 함수"""
    reply_text = ""  # 안전장치 초기값 선언

    try:
        # 구글 최신 표준 규격으로 답변 생성
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
            )
        )
        reply_text = response.text

    except APIError as e:
        print(f"구글 API 에러 발생: {e}")
        if e.code == 429:
            reply_text = "⚠️ 사장님, 현재 김비서에게 질문이 동시에 너무 많이 몰리고 있어요! 약 30초~1분 뒤에 다시 한 번만 말씀해주시겠어요? 🙇‍♂️"
        else:
            reply_text = "😭 사장님, 시스템에 일시적인 오류가 발생했습니다. 잠시 후 다시 시도해주세요!"
            
    except Exception as e:
        print(f"일반 에러 발생: {e}")
        reply_text = "😭 죄송합니다 사장님! 김비서가 잠시 과로로 쓰러졌습니다. 잠시 후 다시 한 번 질문해주세요!"

    # 카카오톡 서버로 전송할 최종 템플릿 구성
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

    try:
        # 타임아웃 5초 설정하여 카카오톡 서버로 답변 배달
        requests.post(callback_url, json=kakao_response, timeout=5)
        print("카카오톡으로 답변 전달 완료!")
    except Exception as kakao_err:
        print(f"카카오 전송 실패: {kakao_err}")


@app.post("/api/chatbot")
async def chatbot_endpoint(request: Request, background_tasks: BackgroundTasks):
    """카카오톡 챗봇 스킬 엔드포인트"""
    try:
        body = await request.json()
        user_message = body.get("userRequest", {}).get("utterance", "")
        callback_url = body.get("userRequest", {}).get("callbackUrl")

        # 1. 카카오 심사가 완료되어 콜백 주소가 들어올 때 (정석 모드)
        if callback_url:
            background_tasks.add_task(process_gemini_and_callback, user_message, callback_url)
            return {
                "version": "2.0",
                "useCallback": True
            }
        
        # 2. 임시 치트키 모드: 카카오 심사 대기 중이라 콜백 주소가 없을 때 실시간 답변
        else:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.7,
                )
            )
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
