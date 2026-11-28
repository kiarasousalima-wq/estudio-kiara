from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class Region(Strict):
    x:int=Field(ge=0,le=95); y:int=Field(ge=0,le=95)
    w:int=Field(ge=8,le=100); h:int=Field(ge=5,le=100)
    visible:bool=True
    @model_validator(mode='after')
    def bounds(self):
        if self.x+self.w>100 or self.y+self.h>100: raise ValueError('Quadro fora da tela.')
        return self
class Regions(Strict):
    header:Region; event:Region; positions:Region; history:Region; next:Region
    mascot:Region=Field(default_factory=lambda:Region(x=0,y=20,w=19,h=65,visible=False))
    animal:Region=Field(default_factory=lambda:Region(x=1,y=65,w=19,h=22,visible=False))
    federal:Region=Field(default_factory=lambda:Region(x=1,y=88,w=98,h=10,visible=False))
    @model_validator(mode='after')
    def required(self):
        if not self.header.visible or not self.event.visible or not self.positions.visible: raise ValueError('Título, estado e resultados são obrigatórios.')
        return self
class Animation(Strict):
    enabled:bool=True
    speed:int=Field(default=100,ge=50,le=150)
    reaction:bool=True
class AnimalAnimation(Strict):
    enabled:bool=True
    speed:int=Field(default=100,ge=50,le=150)
class Scene(Strict):
    animal_animation:AnimalAnimation=Field(default_factory=AnimalAnimation)
    animation:Animation=Field(default_factory=Animation)
    background:str=Field(pattern=r'^#[0-9a-fA-F]{6}$')
    accent:str=Field(pattern=r'^#[0-9a-fA-F]{6}$')
    card:str=Field(pattern=r'^#[0-9a-fA-F]{6}$')
    font:Literal['system','sans','serif']
    number_size:int=Field(ge=22,le=72)
    glow:int=Field(ge=0,le=24)
    regions:Regions
class Scenes(Strict):
    waiting:Scene; results:Scene
class Layout(Strict):
    scenes:Scenes

def default():
    def region(x,y,w,h,visible=True): return dict(x=x,y=y,w=w,h=h,visible=visible)
    def scene(wait):
        common=dict(background='#83064f',accent='#ffda61',card='#5c0644',font='system',number_size=54,glow=8)
        if wait: regions=dict(header=region(32,2,65,21),event=region(35,25,61,17),positions=region(35,44,61,19),history=region(74,44,22,19,False),next=region(35,65,61,19),mascot=region(2,9,29,75),federal=region(1,86,98,12))
        else: regions=dict(header=region(20,1,50,19),event=region(71,2,28,17),positions=region(20,21,54,58),history=region(75,21,24,58),next=region(20,80,79,5),mascot=region(1,15,18,48),animal=region(1,64,18,21),federal=region(1,86,98,12))
        return dict(**common,regions=regions)
    return Layout.model_validate({'scenes':{'waiting':scene(True),'results':scene(False)}})
def initialize(c):
    c.execute('CREATE TABLE IF NOT EXISTS visual_layout(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
    c.execute('INSERT OR IGNORE INTO visual_layout VALUES(1,?)',(default().model_dump_json(),))
def read(c): return Layout.model_validate_json(c.execute('SELECT payload FROM visual_layout WHERE id=1').fetchone()[0]).model_dump()
def write(c,p):
    c.execute('UPDATE visual_layout SET payload=? WHERE id=1',(p.model_dump_json(),)); return p.model_dump()
