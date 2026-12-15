// An owner window uses a single stdio link. No local HTTP endpoint or browser profile.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#import <signal.h>
#include "page.inc"
#ifdef TEST_DESK
#include "test.inc"
#endif

@interface Desk : NSObject <NSApplicationDelegate,NSWindowDelegate,WKNavigationDelegate,WKScriptMessageHandlerWithReply>
@property(strong) WKWebView *web;
@property(strong) NSWindow *window;
@property(strong) NSTask *link;
@property(strong) NSFileHandle *writer;
@property(strong) NSFileHandle *reader;
@property(strong) dispatch_queue_t serial;
@property BOOL first;
#ifdef TEST_DESK
@property(copy) NSString *step;
#endif
@end

@implementation Desk
- (void)webView:(WKWebView *)web decidePolicyForNavigationAction:(WKNavigationAction *)action decisionHandler:(void (^)(WKNavigationActionPolicy))answer {
    BOOL ok=self.first && action.targetFrame.mainFrame && [action.request.URL.absoluteString isEqual:@"about:blank"];
    self.first=NO;
    answer(ok?WKNavigationActionPolicyAllow:WKNavigationActionPolicyCancel);
}
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message replyHandler:(void (^)(id,NSString *))reply {
    if(!message.frameInfo.mainFrame || message.webView!=self.web || ![message.body isKindOfClass:NSDictionary.class] || ![NSJSONSerialization isValidJSONObject:message.body]){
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
- (void)windowWillClose:(NSNotification *)notice {
    [self.writer closeFile];
    [self.web stopLoading];
    [NSApp terminate:nil];
}
- (void)applicationWillTerminate:(NSNotification *)notice {
    [self.writer closeFile];
}
#ifdef TEST_DESK
- (void)webView:(WKWebView *)web didFinishNavigation:(WKNavigation *)navigation {
    NSString *script=[[NSString alloc] initWithBytes:testBytes length:sizeof(testBytes) encoding:NSUTF8StringEncoding];
    [web callAsyncJavaScript:script arguments:@{@"step":self.step} inFrame:nil inContentWorld:WKContentWorld.pageWorld completionHandler:^(id result,NSError *err){
        if(!result || err){fprintf(stderr,"UI stopped: %s\n",err.localizedDescription.UTF8String);exit(3);}
        NSData *body=[NSJSONSerialization dataWithJSONObject:result options:0 error:nil];
        fwrite(body.bytes,1,body.length,stdout);fflush(stdout);
        [web takeSnapshotWithConfiguration:nil completionHandler:^(NSImage *img,NSError *failure){
            if(failure||!img)exit(4);
            NSBitmapImageRep *bitmap=[NSBitmapImageRep imageRepWithData:img.TIFFRepresentation];
            if(![[bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}] writeToFile:@"window.png" atomically:YES])exit(5);
            [self.window close];
        }];
    }];
}
#endif
@end

int main(int argc,const char **argv){
    @autoreleasepool{
        signal(SIGPIPE,SIG_IGN);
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
#ifdef TEST_DESK
        if(argc!=3)return 1;
        NSString *cid=[NSString stringWithUTF8String:argv[1]];
        if([cid rangeOfString:@"^[0-9a-f]{64}$" options:NSRegularExpressionSearch].location==NSNotFound)return 1;
        desk.step=[NSString stringWithUTF8String:argv[2]];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        desk.link.executableURL=[NSURL fileURLWithPath:@"/Applications/Docker.app/Contents/Resources/bin/docker"];
        desk.link.arguments=@[@"--context",@"desktop-linux",@"exec",@"-i",@"--user",@"10001:10001",cid,@"/usr/local/bin/python3.14",@"-ISB",@"/inputs/link.py"];
#else
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        desk.link.executableURL=[NSURL fileURLWithPath:@"/usr/bin/ssh"];
        desk.link.arguments=@[@"-T",@"-a",@"-x",@"-oBatchMode=yes",@"-oStrictHostKeyChecking=yes",
            @"-oClearAllForwardings=yes",@"-oControlMaster=no",@"-oControlPath=none",@"-oUpdateHostKeys=no",
            @"green-owner-rc2",@"green-home-rc2"];
#endif
        if(![desk.link launchAndReturnError:nil])return 2;
        WKWebViewConfiguration *cfg=[WKWebViewConfiguration new];
        cfg.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
        [cfg.userContentController addScriptMessageHandlerWithReply:desk contentWorld:WKContentWorld.pageWorld name:@"home"];
        NSRect frame=NSMakeRect(0,0,960,760);
        desk.window=[[NSWindow alloc] initWithContentRect:frame styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskResizable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
        desk.window.releasedWhenClosed=NO;
        desk.window.title=@"Linux Green  •  Owner Home";
        desk.window.delegate=desk;
        desk.web=[[WKWebView alloc] initWithFrame:frame configuration:cfg];
        desk.web.navigationDelegate=desk;
        desk.first=YES;
        desk.window.contentView=desk.web;
        [desk.window center];
        [desk.window makeKeyAndOrderFront:nil];
#ifndef TEST_DESK
        [NSApp activate];
#endif
        NSString *page=[[NSString alloc] initWithBytes:pageBytes length:sizeof(pageBytes) encoding:NSUTF8StringEncoding];
        [desk.web loadHTMLString:page baseURL:nil];
        [NSApp run];
    }
    return 0;
}
