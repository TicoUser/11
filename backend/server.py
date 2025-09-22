from fastapi import FastAPI, APIRouter, HTTPException, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
from enum import Enum
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Initialize Gemini AI
gemini_api_key = os.environ['GEMINI_API_KEY']

# Enums
class CharacterClass(str, Enum):
    warrior = "Guerreiro"
    mage = "Mago"
    rogue = "Ladino"
    cleric = "Clérigo"
    ranger = "Patrulheiro"
    paladin = "Paladino"

class DifficultyLevel(str, Enum):
    easy = "Fácil"
    medium = "Médio"
    hard = "Difícil"
    expert = "Especialista"

# Models
class Character(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_name: str
    character_name: str
    character_class: CharacterClass
    level: int = 1
    hp: int = 100
    max_hp: int = 100
    mp: int = 50
    max_mp: int = 50
    strength: int = 10
    dexterity: int = 10
    constitution: int = 10
    intelligence: int = 10
    wisdom: int = 10
    charisma: int = 10
    experience: int = 0
    skills: List[str] = []
    spells: List[str] = []
    equipment: List[str] = []
    backstory: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CharacterCreate(BaseModel):
    player_name: str
    character_name: str
    character_class: CharacterClass
    backstory: str = ""

class Campaign(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    theme: str  # D&D, Call of Cthulhu, etc.
    difficulty: DifficultyLevel
    dm_name: str
    max_players: int = 6
    current_players: List[str] = []
    characters: List[str] = []  # Character IDs
    current_scene: str = ""
    story_progress: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    active: bool = True

class CampaignCreate(BaseModel):
    name: str
    description: str
    theme: str
    difficulty: DifficultyLevel
    dm_name: str
    max_players: int = 6

class GameSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    campaign_id: str
    session_number: int
    narrative: List[Dict[str, Any]] = []  # Story progression
    combat_log: List[Dict[str, Any]] = []
    characters_present: List[str] = []
    current_turn: Optional[str] = None
    session_date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed: bool = False

class DiceRoll(BaseModel):
    dice_type: int  # 4, 6, 8, 10, 12, 20
    num_dice: int = 1
    modifier: int = 0
    character_id: Optional[str] = None
    action: str = ""

class DiceRollResult(BaseModel):
    rolls: List[int]
    total: int
    modifier: int
    final_result: int
    success: bool
    message: str

class AIRequest(BaseModel):
    message: str
    campaign_id: str
    character_id: Optional[str] = None
    action_type: str = "general"  # general, combat, skill_check, etc.

class AIResponse(BaseModel):
    response: str
    scene_update: Optional[str] = None
    effects: List[Dict[str, Any]] = []

# Utility functions
def prepare_for_mongo(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
    return data

def parse_from_mongo(item):
    if isinstance(item, dict):
        for key, value in item.items():
            if isinstance(value, str) and key.endswith('_at'):
                try:
                    item[key] = datetime.fromisoformat(value)
                except:
                    pass
    return item

# Helper function to get AI master response
async def get_ai_master_response(prompt: str, campaign_theme: str = "D&D") -> str:
    try:
        # Initialize chat with Gemini
        chat = LlmChat(
            api_key=gemini_api_key,
            session_id=f"rpg_master_{uuid.uuid4()}",
            system_message=f"""Você é um Mestre de RPG experiente especializado em {campaign_theme}. 
            Você deve criar narrativas envolventes, NPCs interessantes, desafios apropriados e 
            gerenciar combates. Seja criativo, dramático e mantenha o suspense. 
            Responda sempre em português brasileiro com rica descrição e atmosfera."""
        ).with_model("gemini", "gemini-2.5-pro")
        
        user_message = UserMessage(text=prompt)
        response = await chat.send_message(user_message)
        return response
    except Exception as e:
        logging.error(f"Error getting AI response: {e}")
        return "O mestre está temporariamente indisponível. Tente novamente em instantes."

# API Routes

# Characters
@api_router.post("/characters", response_model=Character)
async def create_character(character_data: CharacterCreate):
    """Create a new character"""
    # Generate base stats based on class
    base_stats = {
        CharacterClass.warrior: {"hp": 120, "mp": 30, "strength": 15, "constitution": 14},
        CharacterClass.mage: {"hp": 80, "mp": 100, "intelligence": 15, "wisdom": 13},
        CharacterClass.rogue: {"hp": 90, "mp": 40, "dexterity": 15, "charisma": 12},
        CharacterClass.cleric: {"hp": 100, "mp": 80, "wisdom": 15, "constitution": 12},
        CharacterClass.ranger: {"hp": 95, "mp": 60, "dexterity": 14, "wisdom": 13},
        CharacterClass.paladin: {"hp": 115, "mp": 50, "strength": 14, "charisma": 13}
    }
    
    stats = base_stats.get(character_data.character_class, {"hp": 100, "mp": 50})
    
    character = Character(
        player_name=character_data.player_name,
        character_name=character_data.character_name,
        character_class=character_data.character_class,
        backstory=character_data.backstory,
        hp=stats.get("hp", 100),
        max_hp=stats.get("hp", 100),
        mp=stats.get("mp", 50),
        max_mp=stats.get("mp", 50),
        strength=stats.get("strength", 10),
        dexterity=stats.get("dexterity", 10),
        constitution=stats.get("constitution", 10),
        intelligence=stats.get("intelligence", 10),
        wisdom=stats.get("wisdom", 10),
        charisma=stats.get("charisma", 10)
    )
    
    character_dict = prepare_for_mongo(character.dict())
    await db.characters.insert_one(character_dict)
    return character

@api_router.get("/characters", response_model=List[Character])
async def get_characters():
    """Get all characters"""
    characters = await db.characters.find().to_list(1000)
    return [Character(**parse_from_mongo(char)) for char in characters]

@api_router.get("/characters/{character_id}", response_model=Character)
async def get_character(character_id: str):
    """Get a specific character"""
    character = await db.characters.find_one({"id": character_id})
    if not character:
        raise HTTPException(status_code=404, detail="Personagem não encontrado")
    return Character(**parse_from_mongo(character))

# Campaigns
@api_router.post("/campaigns", response_model=Campaign)
async def create_campaign(campaign_data: CampaignCreate):
    """Create a new campaign"""
    campaign = Campaign(
        name=campaign_data.name,
        description=campaign_data.description,
        theme=campaign_data.theme,
        difficulty=campaign_data.difficulty,
        dm_name=campaign_data.dm_name,
        max_players=campaign_data.max_players
    )
    
    campaign_dict = prepare_for_mongo(campaign.dict())
    await db.campaigns.insert_one(campaign_dict)
    return campaign

@api_router.get("/campaigns", response_model=List[Campaign])
async def get_campaigns():
    """Get all campaigns"""
    campaigns = await db.campaigns.find().to_list(1000)
    return [Campaign(**parse_from_mongo(camp)) for camp in campaigns]

@api_router.get("/campaigns/{campaign_id}", response_model=Campaign)
async def get_campaign(campaign_id: str):
    """Get a specific campaign"""
    campaign = await db.campaigns.find_one({"id": campaign_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")
    return Campaign(**parse_from_mongo(campaign))

# Dice Rolling
@api_router.post("/dice/roll", response_model=DiceRollResult)
async def roll_dice(dice_data: DiceRoll):
    """Roll dice and return results"""
    import random
    
    rolls = [random.randint(1, dice_data.dice_type) for _ in range(dice_data.num_dice)]
    total = sum(rolls)
    final_result = total + dice_data.modifier
    
    # Determine success (basic logic - can be expanded)
    success = False
    message = ""
    
    if dice_data.dice_type == 20:  # D20 system
        if max(rolls) == 20:
            success = True
            message = "CRÍTICO! Sucesso automático!"
        elif max(rolls) == 1:
            success = False
            message = "FALHA CRÍTICA!"
        else:
            success = final_result >= 15  # Basic DC
            message = "Sucesso!" if success else "Falhou..."
    else:
        success = final_result > (dice_data.dice_type * dice_data.num_dice * 0.6)
        message = "Sucesso!" if success else "Falhou..."
    
    return DiceRollResult(
        rolls=rolls,
        total=total,
        modifier=dice_data.modifier,
        final_result=final_result,
        success=success,
        message=message
    )

# AI Master
@api_router.post("/ai/master", response_model=AIResponse)
async def get_master_response(ai_request: AIRequest):
    """Get response from AI master"""
    try:
        # Get campaign info for context
        campaign = await db.campaigns.find_one({"id": ai_request.campaign_id})
        if not campaign:
            raise HTTPException(status_code=404, detail="Campanha não encontrada")
        
        # Build context prompt
        context = f"""
        Campanha: {campaign['name']}
        Tema: {campaign['theme']}
        Dificuldade: {campaign['difficulty']}
        Descrição: {campaign['description']}
        Cena Atual: {campaign.get('current_scene', 'Início da aventura')}
        
        Solicitação do jogador: {ai_request.message}
        Tipo de ação: {ai_request.action_type}
        """
        
        response = await get_ai_master_response(context, campaign['theme'])
        
        # Update campaign scene if needed
        scene_update = None
        if ai_request.action_type in ["general", "exploration"]:
            scene_update = f"Atualizada pela ação: {ai_request.message[:50]}..."
        
        return AIResponse(
            response=response,
            scene_update=scene_update,
            effects=[]
        )
        
    except Exception as e:
        logging.error(f"Error in AI master endpoint: {e}")
        raise HTTPException(status_code=500, detail="Erro interno do servidor")

# Game Sessions
@api_router.post("/sessions", response_model=GameSession)
async def create_game_session(campaign_id: str):
    """Create a new game session"""
    campaign = await db.campaigns.find_one({"id": campaign_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campanha não encontrada")
    
    # Count existing sessions for this campaign
    session_count = await db.game_sessions.count_documents({"campaign_id": campaign_id})
    
    session = GameSession(
        campaign_id=campaign_id,
        session_number=session_count + 1,
        characters_present=campaign.get('characters', [])
    )
    
    session_dict = prepare_for_mongo(session.dict())
    await db.game_sessions.insert_one(session_dict)
    return session

@api_router.get("/sessions/{campaign_id}", response_model=List[GameSession])
async def get_campaign_sessions(campaign_id: str):
    """Get all sessions for a campaign"""
    sessions = await db.game_sessions.find({"campaign_id": campaign_id}).to_list(1000)
    return [GameSession(**parse_from_mongo(session)) for session in sessions]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()