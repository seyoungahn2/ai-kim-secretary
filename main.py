import os
import requests
from fastapi import FastAPI, Request, BackgroundTasks
from google import genai
from google.genai import types  # 최신 SDK의 설정 타입을 위해 임포트
from google.genai.errors import APIError  # 구글 API 에러 처리를 위해 임포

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
    reply_text = ""  # 🌟 [안전장치] 여기에 초기값을 먼저 선언해 줍니다!

    try:
        # 개선 포인트 1: system_instruction을 config 인자로 분리 유입
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7, # 답변의 창의성 조절 (필요시)
            )
        )
        reply_text = response.text

    # 개선 포인트 2: 구글 API 에러(특히 429 한도초과) 구체적 대응
    except APIError as e:
        print(f"구글 API 에러 발생: {e}")
        if e.code == 429:
            reply_text = "⚠️ 사장님, 현재 김비서에게 질문이 동시에 너무 많이 몰리고 있어요! 약 30초~1분 뒤에 다시 한 번만 말씀해주시겠어요? 🙇‍♂️"
        else:
            reply_text = "😭 사장님, 시스템에 일시적인 시스템 오류가 발생했습니다. 잠시 후 다시 시도해주세요!"
            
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
        # 개선 포인트 4: 타임아웃(timeout=5) 설정으로 무한 대기 방지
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

        # 카카오톡 챗봇 설정에서 '이 봇은 콜백을 사용합니다'가 켜져 있어야 callback_url이 들어옵니다.
        if callback_url:
            background_tasks.add_task(process_gemini_and_callback, user_message, callback_url)
            return {
                "version": "2.0",
                "useCallback": True
            }
        else:
            # 개선 포인트 3: 콜백이 없는 요청은 5초 타임아웃 리스크가 있으므로 경고 텍스트 반환
            return {
                "version": "2.0",
                "template": {
                    "outputs": [{"simpleText": {"text": "⚠️ 카카오톡 설정에서 '설정 > 전문 데이터 > Callback URL 사용'을 활성화해주세요!"}}]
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
