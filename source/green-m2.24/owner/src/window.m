// Local Green Owner. One typed stdio protocol and a nonpersistent WebKit view.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#import <signal.h>
#import <sys/stat.h>
#import <unistd.h>
#include "page.inc"
#ifdef TEST_DESK
#include "test.inc"
#endif

static BOOL match(NSString *s, NSString *pattern) {
    if (![s isKindOfClass:NSString.class] || !s.length) return NO;
    NSRange range=[s rangeOfString:pattern options:NSRegularExpressionSearch];
    return range.location==0 && range.length==s.length;
}
static BOOL exact(id data, NSString *words) {
    return [data isKindOfClass:NSDictionary.class] &&
           [[NSSet setWithArray:[data allKeys]] isEqual:[NSSet setWithArray:[words componentsSeparatedByString:@" "]]];
}
static BOOL textOK(id s, NSUInteger max) {
    return [s isKindOfClass:NSString.class] && [s length]>0 && [s lengthOfBytesUsingEncoding:NSUTF8StringEncoding]<=max &&
           [s rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location==NSNotFound;
}
static BOOL number(id n, long long lo, long long hi) {
    if (![n isKindOfClass:NSNumber.class] || CFGetTypeID((__bridge CFTypeRef)n)==CFBooleanGetTypeID()) return NO;
    long long i=[n longLongValue];
    return [n doubleValue]==(double)i && i>=lo && i<=hi;
}
static BOOL validRequest(NSDictionary *m, BOOL readOnly) {
    if (!exact(m,@"action value") || ![m[@"action"] isKindOfClass:NSString.class]) return NO;
    NSString *op=m[@"action"];
    id v=m[@"value"];
    if ([op isEqual:@"state"]) return v==NSNull.null;
    if (readOnly) return NO;
    if ([op isEqual:@"setup"]) return exact(v,@"approval until server") && [v[@"approval"] isEqual:@"APPROVE 3"] &&
        number(v[@"until"],1,9007199254740991LL) && match(v[@"server"],@"[0-9a-f]{32}");
    if ([op isEqual:@"item_preview"]) return exact(v,@"name words item label total") && textOK(v[@"name"],320) &&
        textOK(v[@"words"],1024) && textOK(v[@"label"],320) && match(v[@"item"],@"[A-Za-z0-9_-]{1,40}") && number(v[@"total"],0,1000);
    if ([op isEqual:@"exam"] || [op isEqual:@"admit"]) return match(v,@"[0-9a-f]{64}");
    if ([op isEqual:@"stop"]) return exact(v,@"domain id revision") && match(v[@"domain"],@"item_[0-9a-f]{24}") &&
        match(v[@"id"],@"[0-9a-f]{64}") && number(v[@"revision"],1,9007199254740991LL);
    if (![op isEqual:@"discovery_list_here"] || !exact(v,@"id terms") || !match(v[@"id"],@"[0-9a-f]{64}")) return NO;
    id t=v[@"terms"];
    return exact(t,@"unit price_minor quantity currency delivery") && [t[@"currency"] isEqual:@"GAME_EUR"] &&
        [t[@"delivery"] isEqual:@"local_pickup"] && number(t[@"quantity"],1,1) && number(t[@"price_minor"],1,100000) && textOK(t[@"unit"],32);
}
static void sendJSON(id data) {
    NSData *body=[NSJSONSerialization dataWithJSONObject:data options:NSJSONWritingSortedKeys error:nil];
    if (!body) exit(3);
    fwrite(body.bytes,1,body.length,stdout);
    fputc('\n',stdout);fflush(stdout);
}
@interface Desk : NSObject <NSApplicationDelegate,NSWindowDelegate,WKNavigationDelegate,WKScriptMessageHandlerWithReply>
@property(strong) WKWebView *web;
@property(strong) NSWindow *window;
@property(strong) NSTask *link;
@property(strong) NSFileHandle *writer;
@property(strong) NSFileHandle *reader;
@property(strong) dispatch_queue_t serial;
@property(strong) NSString *config;
@property BOOL first;
@property BOOL status;
@property BOOL closing;
#ifdef TEST_DESK
@property(copy) NSString *step;
#endif
@end

@implementation Desk
- (BOOL)applicationShouldSaveSecureApplicationState:(NSApplication *)app { return NO; }
- (BOOL)applicationShouldRestoreSecureApplicationState:(NSApplication *)app { return NO; }
- (void)webView:(WKWebView *)web decidePolicyForNavigationAction:(WKNavigationAction *)action decisionHandler:(void (^)(WKNavigationActionPolicy))answer {
    BOOL ok=self.first && !action.shouldPerformDownload && action.targetFrame.mainFrame && [action.request.URL.absoluteString isEqual:@"about:blank"];
    self.first=NO;
    answer(ok?WKNavigationActionPolicyAllow:WKNavigationActionPolicyCancel);
}
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message replyHandler:(void (^)(id,NSString *))reply {
    if(self.closing || !message.frameInfo.mainFrame || message.webView!=self.web ||
       !validRequest(message.body,self.status) || ![NSJSONSerialization isValidJSONObject:message.body]){
        reply(nil,@"Invalid request");return;
    }
    NSMutableData *line=[[NSJSONSerialization dataWithJSONObject:message.body options:0 error:nil] mutableCopy];
    [line appendBytes:"\n" length:1];
    if(line.length>16384){reply(nil,@"Request too large");return;}
    dispatch_async(self.serial,^{
        NSDictionary *result=nil;
        @try {
            if(self.link.isRunning && [self.writer writeData:line error:nil]){
                NSMutableData *response=[NSMutableData data];
                while(response.length<=1048576){
                    NSData *part=self.reader.availableData;
                    if(!part.length)break;
                    [response appendData:part];
                    if(((const char *)part.bytes)[part.length-1]=='\n'){
                        if(response.length<=1048576){
                            id decoded=[NSJSONSerialization JSONObjectWithData:response options:0 error:nil];
                            if([decoded isKindOfClass:NSDictionary.class])result=decoded;
                        }
                        break;
                    }
                }
            }
        } @catch(NSException *e) { result=nil; }
        dispatch_async(dispatch_get_main_queue(),^{reply(result,result?nil:@"Link unavailable");});
    });
}
- (void)disconnect {
    if (self.closing) return;
    self.closing=YES;
    [self.writer closeFile];
    [self.web stopLoading];
    if (self.link.running) {
        dispatch_semaphore_t closed=dispatch_semaphore_create(0);
        NSTask *link=self.link;
        dispatch_async(self.serial,^{ [link waitUntilExit]; dispatch_semaphore_signal(closed); });
        if (dispatch_semaphore_wait(closed,dispatch_time(DISPATCH_TIME_NOW,5*NSEC_PER_SEC))!=0 && self.link.running) {
            [self.link terminate];
            [self.link waitUntilExit];
        }
    }
    rmdir(self.config.fileSystemRepresentation);
    if(self.status)fprintf(stderr,"Owner transport stopped (%d)\n",self.link.terminationStatus);
}
- (void)windowWillClose:(NSNotification *)notice {
    [self disconnect];
    [NSApp terminate:nil];
}
- (void)applicationWillTerminate:(NSNotification *)notice { [self disconnect]; }
- (void)webView:(WKWebView *)web didFinishNavigation:(WKNavigation *)navigation {
    NSString *script = @"for(let n=0;n<400 && !document.body.dataset.last;n++) await new Promise(resolve=>setTimeout(resolve,50));"
                       @"if(document.body.dataset.last!=='state'||!current)throw Error('Status unavailable');"
                       @"return {state:current,screen:document.body.innerText};";
    NSString *step=@"status";
#ifdef TEST_DESK
    script=[[NSString alloc] initWithBytes:testBytes length:sizeof(testBytes) encoding:NSUTF8StringEncoding];
    step=self.step;
#else
    if(!self.status)return;
#endif
    [web callAsyncJavaScript:script arguments:@{@"step":step} inFrame:nil inContentWorld:WKContentWorld.pageWorld completionHandler:^(id result,NSError *err){
        if(!result || err){fprintf(stderr,"Owner read stopped\n");[self disconnect];exit(3);}
        sendJSON(result);
#ifdef TEST_DESK
        [web takeSnapshotWithConfiguration:nil completionHandler:^(NSImage *img,NSError *failure){
            if(failure||!img){[self disconnect];exit(4);}
            NSBitmapImageRep *bitmap=[NSBitmapImageRep imageRepWithData:img.TIFFRepresentation];
            if(![[bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}] writeToFile:@"window.png" atomically:YES]){
                [self disconnect];exit(5);
            }
            if([self.step isEqual:@"hold"]){
                dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
                    char line[12]={0};
                    if(!fgets(line,sizeof line,stdin)||strcmp(line,"close\n"))exit(7);
                    dispatch_async(dispatch_get_main_queue(),^{self.step=@"refresh";[self webView:web didFinishNavigation:nil];});
                });
            }else [self.window close];
        }];
#else
        [self.window close];
#endif
    }];
}
@end

static NSString *prompt(void) {
    NSAlert *dialog=[NSAlert new];
    dialog.messageText=@"Connect to the local Linux owner";
    dialog.informativeText=@"Paste the full 64-character container ID from the verified Green Linux service. Only use your own isolated local training service.";
    NSTextField *field=[[NSTextField alloc]initWithFrame:NSMakeRect(0,0,560,26)];
    dialog.accessoryView=field;
    [dialog addButtonWithTitle:@"Connect"];
    [dialog addButtonWithTitle:@"Cancel"];
    [dialog.window setInitialFirstResponder:field];
    return [dialog runModal]==NSAlertFirstButtonReturn ? field.stringValue : nil;
}
static BOOL localSocket(NSString *path) {
    if (!match(path,@"/Users/[a-zA-Z0-9._-]+/[.]docker/run/docker[.]sock") ||
        ![path.stringByStandardizingPath isEqual:path])return NO;
    struct stat st;
    if (lstat(path.fileSystemRepresentation,&st) || !S_ISSOCK(st.st_mode) || st.st_uid!=getuid()) return NO;
    for(int n=0;n<3;n++) {
        path=path.stringByDeletingLastPathComponent;
        if(lstat(path.fileSystemRepresentation,&st)||!S_ISDIR(st.st_mode)||st.st_uid!=getuid())return NO;
    }
    return YES;
}
static BOOL localService(NSTask *connection, NSString *cid) {
    // Match the Linux launcher's immutable image and isolation checks before
    // opening the stdio control channel. Never attach to an arbitrary container.
    NSTask *audit=[NSTask new];
    audit.executableURL=connection.executableURL;
    audit.environment=connection.environment;
    NSString *format=@"{{.Id}} {{index .Config.Labels \"purpose\"}} {{.Config.Image}} {{.HostConfig.NetworkMode}} {{.Config.User}} {{.HostConfig.ReadonlyRootfs}} {{.State.Running}}";
    audit.arguments=[[connection.arguments subarrayWithRange:NSMakeRange(0,4)]
                     arrayByAddingObjectsFromArray:@[@"inspect",@"--type",@"container",@"--format",format,cid]];
    audit.standardInput=NSFileHandle.fileHandleWithNullDevice;
    audit.standardError=NSFileHandle.fileHandleWithNullDevice;
    NSPipe *response=[NSPipe pipe];
    audit.standardOutput=response;
    if (![audit launchAndReturnError:nil])return NO;
    NSData *answer=[response.fileHandleForReading readDataToEndOfFile];
    [audit waitUntilExit];
    NSString *expected=[cid stringByAppendingString:@" green.private.m224 python@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56 none 10001:10001 true true\n"];
    return audit.terminationStatus==0 && [answer isEqual:[expected dataUsingEncoding:NSUTF8StringEncoding]];
}
int main(int argc,const char **argv){
    @autoreleasepool{
        signal(SIGPIPE,SIG_IGN);
        umask(0077);
        [NSApplication sharedApplication];
        Desk *desk=[Desk new];
        desk.serial=dispatch_queue_create("green.owner.stdio",DISPATCH_QUEUE_SERIAL);
        desk.link=[NSTask new];
        NSPipe *inPipe=[NSPipe pipe], *outPipe=[NSPipe pipe];
        desk.link.standardInput=inPipe;
        desk.link.standardOutput=outPipe;
        desk.link.standardError=NSFileHandle.fileHandleWithNullDevice;
        desk.writer=inPipe.fileHandleForWriting;
        desk.reader=outPipe.fileHandleForReading;
        NSString *cid=nil;
        NSString *socket=[NSHomeDirectory() stringByAppendingPathComponent:@".docker/run/docker.sock"];
#ifdef TEST_DESK
        if(argc!=4)return 1;
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        cid=[NSString stringWithUTF8String:argv[1]];
        socket=[NSString stringWithUTF8String:argv[2]];
        desk.step=[NSString stringWithUTF8String:argv[3]];
#else
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        if(argc==1){
            [NSApp activate];
            cid=prompt();
            if(!cid)return 0;
        }else{
            if(argc<3 || argc>4)return 1;
            desk.status=strcmp(argv[1],"--status")==0;
            if(!desk.status && strcmp(argv[1],"--local"))return 1;
            cid=[NSString stringWithUTF8String:argv[2]];
            if(argc==4)socket=[NSString stringWithUTF8String:argv[3]];
        }
#endif
        NSString *docker=@"/Applications/Docker.app/Contents/Resources/bin/docker";
        if(getuid()==0 || !match(cid,@"[a-f0-9]{64}") || !localSocket(socket) ||
           ![NSFileManager.defaultManager isExecutableFileAtPath:docker]) {
            if(argc==1){
                NSAlert *bad=[NSAlert new];
                bad.messageText=@"Could not verify the local connection";
                bad.informativeText=@"Check the full container ID, Docker Desktop and your local Docker socket. No connection was opened.";
                [bad runModal];
            }
            return 1;
        }
        NSString *tmp=[NSTemporaryDirectory() stringByAppendingPathComponent:@"GreenOwner.XXXXXXXX"];
        char path[PATH_MAX];
        if(![tmp getFileSystemRepresentation:path maxLength:sizeof(path)]||!mkdtemp(path))return 2;
        desk.config=[NSString stringWithUTF8String:path];
        desk.link.executableURL=[NSURL fileURLWithPath:docker];
        desk.link.arguments=@[@"--config",desk.config,@"--host",[@"unix://" stringByAppendingString:socket],
                              @"exec",@"-i",@"--user",@"10001:10001",cid,@"/usr/local/bin/python3.14",@"-ISB",@"/inputs/link.py"];
        desk.link.environment=@{@"HOME":desk.config, @"TMPDIR":desk.config, @"DOCKER_CONFIG":desk.config, @"PATH":@"/usr/bin:/bin"};
        if(!localService(desk.link,cid)){
            rmdir(path);
            if(argc==1){
                NSAlert *other=[NSAlert new];
                other.messageText=@"No verified local service";
                other.informativeText=@"Start the isolated Green M2.24 Linux service and check its full container ID. No owner channel was opened.";
                [other runModal];
            }
            return 6;
        }
        if(![desk.link launchAndReturnError:nil]){rmdir(path);return 2;}
        WKWebViewConfiguration *cfg=[WKWebViewConfiguration new];
        cfg.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
        [cfg.userContentController addScriptMessageHandlerWithReply:desk contentWorld:WKContentWorld.pageWorld name:@"home"];
        NSRect frame=NSMakeRect(0,0,960,760);
        desk.window=[[NSWindow alloc] initWithContentRect:frame styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskResizable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
        desk.window.releasedWhenClosed=NO;
        desk.window.restorable=NO;
        desk.window.title=@"Green M2.24  •  Local Linux owner";
        desk.window.delegate=desk;
        desk.web=[[WKWebView alloc] initWithFrame:frame configuration:cfg];
        desk.web.navigationDelegate=desk;
        desk.first=YES;
        desk.window.contentView=desk.web;
        [desk.window center];
        [desk.window makeKeyAndOrderFront:nil];
#ifndef TEST_DESK
        if(!desk.status)[NSApp activate];
#endif
        NSString *page=[[NSString alloc] initWithBytes:pageBytes length:sizeof(pageBytes) encoding:NSUTF8StringEncoding];
        [desk.web loadHTMLString:page baseURL:nil];
        [NSApp run];
    }
    return 0;
}
