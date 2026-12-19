import pygame

class Slider():
    def __init__(self,window:pygame.Surface, pos:tuple, size:tuple):
        self.x=pos[0]
        self.y=pos[1]
        self.size=size
        self.win=window
        self.currval=300
    def draw(self):
        self.rec=pygame.Rect(self.x,self.y,self.size[0],self.size[1])
        recup=pygame.Rect(self.x,self.y+self.size[1]-self.currval,self.size[0],self.currval)
        pygame.draw.rect(self.win,(100,100,100),self.rec)
        pygame.draw.rect(self.win,(255,0,0),recup)
    def touching(self):
        mp=pygame.mouse.get_pos()
        if self.rec.collidepoint(mp[0],mp[1]):
            self.currval=self.size[1]-(mp[1]-self.y)
            return True
        return False
    def retval(self):
        return(self.currval/self.size[1])



if __name__=="__main__":
    win=pygame.display.set_mode((900,500))
    run=True

    sl=Slider(win,(50,50),(100,300))
    while run:
        for event in pygame.event.get():
            if event.type==pygame.QUIT:
                run=False
        m=pygame.mouse.get_pressed()
        if m[0]:
            sl.touching()
        win.fill((0,0,0))
        sl.draw()
        print(sl.retval())
        pygame.display.update()

    pygame.quit()